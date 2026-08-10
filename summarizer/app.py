import os
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODEL_NAME = os.getenv("HF_SUMMARY_MODEL", "sshleifer/distilbart-cnn-12-6")
MAX_INPUT_CHARS = int(os.getenv("SUMMARIZER_CHUNK_CHARS", "900"))

_model = None
_tokenizer = None


def _chunk_text(text: str, chunk_size: int) -> list[str]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            for i in range(0, len(paragraph), chunk_size):
                chunks.append(paragraph[i : i + chunk_size].strip())
            continue

        candidate = f"{current}\n\n{paragraph}".strip() if current else paragraph
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            current = paragraph

    if current:
        chunks.append(current.strip())

    return chunks or [text[:chunk_size]]


def _summarize_chunk(text: str, max_length: int, min_length: int) -> str:
    inputs = _tokenizer(
        text,
        max_length=1024,
        truncation=True,
        return_tensors="pt",
    )
    summary_ids = _model.generate(
        inputs["input_ids"],
        max_length=max_length,
        min_length=min(min_length, max(20, max_length // 3)),
        num_beams=4,
        early_stopping=True,
    )
    return _tokenizer.decode(summary_ids[0], skip_special_tokens=True).strip()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _model, _tokenizer

    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    print(f"Loading summarization model: {MODEL_NAME}")
    _tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    _model = AutoModelForSeq2SeqLM.from_pretrained(MODEL_NAME)
    _model.eval()
    print("Summarization model ready")
    yield


app = FastAPI(title="Story Quiz Summarizer", lifespan=lifespan)


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=50, max_length=15000)
    max_length: int = Field(default=180, ge=60, le=400)
    min_length: int = Field(default=60, ge=20, le=200)


class SummarizeResponse(BaseModel):
    summary: str
    model: str
    chunks: int


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "story-quiz-summarizer",
        "model": MODEL_NAME,
        "model_loaded": _model is not None,
    }


@app.post("/summarize", response_model=SummarizeResponse)
async def summarize(body: SummarizeRequest):
    if _model is None or _tokenizer is None:
        raise HTTPException(status_code=503, detail="Summarization model is not loaded")

    chunks = _chunk_text(body.text, MAX_INPUT_CHARS)
    per_chunk_max = max(80, min(body.max_length, body.max_length // max(len(chunks), 1) + 40))
    per_chunk_min = max(25, min(body.min_length, per_chunk_max // 2))

    parts: list[str] = []
    for chunk in chunks:
        part = _summarize_chunk(chunk, per_chunk_max, per_chunk_min)
        if part:
            parts.append(part)

    summary = " ".join(parts).strip()
    if not summary:
        raise HTTPException(status_code=422, detail="Could not generate a summary from this text")

    if len(summary) > body.max_length * 2 and len(parts) > 1:
        summary = _summarize_chunk(summary, body.max_length, body.min_length)

    return SummarizeResponse(summary=summary, model=MODEL_NAME, chunks=len(chunks))
