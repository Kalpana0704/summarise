import logging
import os

import httpx

from .extractive_summary import extractive_summary

logger = logging.getLogger(__name__)


def summarize_story(story):
    base_url = (os.getenv('SUMMARIZER_URL') or '').rstrip('/')
    if base_url:
        try:
            return {'summary': call_huggingface_summarizer(base_url, story), 'source': 'huggingface'}
        except (httpx.HTTPError, RuntimeError, ValueError):
            logger.warning('Hugging Face summarizer unavailable, using extractive fallback')
    return {'summary': extractive_summary(story), 'source': 'extractive'}


def call_huggingface_summarizer(base_url, story):
    timeout = int(os.getenv('SUMMARIZER_TIMEOUT_MS') or 120_000) / 1000
    response = httpx.post(f'{base_url}/summarize', json={'text': story}, timeout=timeout)
    response.raise_for_status()
    data = response.json()
    summary = data.get('summary') if isinstance(data, dict) else None
    if not isinstance(summary, str) or not summary.strip():
        raise RuntimeError('Summarizer returned an empty summary')
    return summary.strip()
