import json

import httpx
import pytest
from fpdf import FPDF

from apps.quizzes.services import ai, summarizer
from apps.quizzes.services.pdf_extract import extract_text_from_pdf

STORY = (
    'Mara carried a lantern into the forest. She followed a silver stream to a quiet village. '
    'A baker helped her find an old map. At dawn Mara returned safely to her family.'
)


def test_huggingface_summary(monkeypatch):
    monkeypatch.setenv('SUMMARIZER_URL', 'http://localhost:8000')
    def post(url, *, json, **kwargs):
        assert url == 'http://localhost:8000/summarize'
        assert json == {'text': STORY}
        return httpx.Response(200, json={'summary': 'Mara found a map.'}, request=httpx.Request('POST', url))
    monkeypatch.setattr(httpx, 'post', post)
    assert summarizer.summarize_story(STORY) == {'summary': 'Mara found a map.', 'source': 'huggingface'}


def test_provider_failure_preserves_quiz_format(monkeypatch):
    monkeypatch.setenv('SUMMARIZER_URL', '')
    monkeypatch.setenv('AI_PROVIDER', 'groq')
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')
    monkeypatch.setattr(httpx, 'post', lambda *args, **kwargs: httpx.Response(429))
    result = ai.generate_quiz(STORY, 'medium')
    assert result['summary']
    assert ai.parse_questions(json.dumps(result['questions']))


def test_prompt_and_llm_quiz(monkeypatch):
    monkeypatch.setenv('SUMMARIZER_URL', '')
    monkeypatch.setenv('AI_PROVIDER', 'ollama')
    questions = [{'question': 'Who carried the lantern?', 'correct': 'A', 'options': [
        {'letter': letter, 'text': text} for letter, text in zip('ABCD', ('Mara', 'Baker', 'Tom', 'Jane'))
    ]}] * 5
    def post(url, *, json, headers, **kwargs):
        assert url.endswith('/chat/completions')
        assert 'character motivations' in json['messages'][1]['content']
        return httpx.Response(200, json={'choices': [{'message': {'content': content}}]})
    content = json.dumps({'questions': questions})
    monkeypatch.setattr(httpx, 'post', post)
    assert ai.generate_quiz(STORY, 'medium')['questions'] == questions


def test_invalid_llm_output():
    with pytest.raises(ai.ProviderError):
        ai.parse_questions('{"questions": [{"question": "Missing options"}]}')


def test_pdf_extraction():
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font('Helvetica', size=12)
    pdf.multi_cell(0, 8, STORY)
    assert extract_text_from_pdf(pdf.output(), 'application/pdf') == STORY
    with pytest.raises(ValueError, match='Please upload a PDF'):
        extract_text_from_pdf(b'not a pdf', 'application/pdf')


def test_summarizer_timeout_uses_extractive_summary(monkeypatch):
    monkeypatch.setenv('SUMMARIZER_URL', 'http://localhost:8000')

    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout('timed out')

    monkeypatch.setattr(httpx, 'post', timeout)
    result = summarizer.summarize_story(STORY)
    assert result['source'] == 'extractive'
    assert result['summary']


def test_generation_tries_next_provider(monkeypatch):
    monkeypatch.setenv('SUMMARIZER_URL', '')
    monkeypatch.setenv('AI_PROVIDER', '')
    monkeypatch.setenv('GROQ_API_KEY', 'test-key')
    monkeypatch.setenv('OLLAMA_ENABLED', 'true')
    attempted = []
    questions = ai.generate_rule_based_quiz(STORY, STORY, 'easy')

    def post(url, **kwargs):
        attempted.append(url)
        if len(attempted) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps(questions)}}]})

    monkeypatch.setattr(httpx, 'post', post)
    assert ai.generate_quiz(STORY, 'easy')['questions'] == questions
    assert len(attempted) == 2
    assert 'groq.com' in attempted[0]


def test_gemini_quota_tries_next_model(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    monkeypatch.setenv('GEMINI_MODEL', 'preferred-model')
    questions = ai.generate_rule_based_quiz(STORY, STORY, 'easy')
    requests = []

    def post(url, *, json, headers, **kwargs):
        requests.append(url)
        assert headers == {'x-goog-api-key': 'test-key'}
        assert json['contents'][0]['parts'][0]['text'] == 'the prompt'
        if len(requests) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={'candidates': [{'content': {'parts': [{'text': content}]}}]})

    content = json.dumps({'questions': questions})
    monkeypatch.setattr(httpx, 'post', post)
    assert ai.gemini_questions('the prompt') == questions
    assert requests[0].endswith('/preferred-model:generateContent')
    assert requests[1].endswith(f'/{ai.GEMINI_MODELS[0]}:generateContent')


@pytest.mark.parametrize('provider,key', [('github', 'GITHUB_TOKEN'), ('openai', 'OPENAI_API_KEY')])
def test_openai_compatible_configuration(monkeypatch, provider, key):
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    monkeypatch.setenv(key, 'test-key')
    monkeypatch.setenv('AI_PROVIDER', provider)
    monkeypatch.setenv('AI_BASE_URL', 'https://models.example.test/v1/')
    monkeypatch.setenv('AI_MODEL', 'test-model')
    monkeypatch.setenv('SUMMARIZER_URL', '')
    questions = ai.generate_rule_based_quiz(STORY, STORY, 'easy')

    def post(url, *, json, headers, **kwargs):
        assert url == 'https://models.example.test/v1/chat/completions'
        assert headers == {'Authorization': 'Bearer test-key'}
        assert json['model'] == 'test-model'
        assert STORY in json['messages'][1]['content']
        return httpx.Response(200, json={'choices': [{'message': {'content': content}}]})

    content = json.dumps({'questions': questions})
    monkeypatch.setattr(httpx, 'post', post)
    assert ai.generate_quiz(STORY, 'easy')['questions'] == questions
