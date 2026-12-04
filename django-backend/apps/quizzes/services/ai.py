import json
import logging
import os
import re

import httpx
from rest_framework.exceptions import APIException

from apps.quizzes.serializers import QuestionSerializer
from .rule_based_quiz import generate_rule_based_quiz
from .summarizer import summarize_story

logger = logging.getLogger(__name__)
DIFFICULTY = {
    'easy': 'Use simple vocabulary and straightforward questions about main events.',
    'medium': 'Include questions about character motivations and key plot details.',
    'hard': 'Include inference, theme, and subtle detail questions.',
}
GEMINI_MODELS = ('gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-2.5-flash-lite')


class ProviderError(Exception):
    def __init__(self, *, quota=False):
        self.quota = quota


def build_prompt(summary, story, difficulty):
    example = {'questions': [{
        'question': 'Question text',
        'options': [{'letter': letter, 'text': f'Option {letter}'} for letter in 'ABCD'],
        'correct': 'A',
    }]}
    return (
        'You are an educational assistant. Create exactly 5 multiple-choice questions based on the story summary below.\n'
        'Use the original story only when you need extra context for harder questions.\n\n'
        f'Difficulty: {difficulty}. {DIFFICULTY[difficulty]}\n\n'
        'Return ONLY valid JSON in this exact shape (no markdown, no extra text):\n'
        f'{json.dumps(example, indent=2)}\n\n'
        f'Summary:\n{summary}\n\nOriginal story (for context):\n{story[:4000]}'
    )


def parse_questions(content):
    try:
        payload = json.loads(re.sub(r'```json\s*|\s*```', '', content).strip())
    except (TypeError, ValueError) as exc:
        raise ProviderError() from exc
    questions = payload.get('questions') if isinstance(payload, dict) else payload
    serializer = QuestionSerializer(data=questions, many=True, min_length=5, max_length=5)
    if not serializer.is_valid():
        raise ProviderError()
    return serializer.validated_data


def post_json(url, *, payload, headers):
    try:
        response = httpx.post(url, json=payload, headers=headers, timeout=float(os.getenv('AI_TIMEOUT_SECONDS', '20')))
        if response.status_code == 429:
            raise ProviderError(quota=True)
        if response.is_error:
            try:
                quota = response.json().get('error', {}).get('status') == 'RESOURCE_EXHAUSTED'
            except (AttributeError, ValueError):
                quota = False
            raise ProviderError(quota=quota)
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError() from exc


def gemini_questions(prompt):
    key = os.getenv('GEMINI_API_KEY')
    if not key:
        raise ProviderError()
    models = dict.fromkeys(filter(None, (os.getenv('GEMINI_MODEL'), *GEMINI_MODELS)))
    for model in models:
        try:
            data = post_json(
                f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                headers={'x-goog-api-key': key},
                payload={'contents': [{'parts': [{'text': prompt}]}],
                         'generationConfig': {'temperature': 0.7, 'maxOutputTokens': 3072}},
            )
            return parse_questions(data['candidates'][0]['content']['parts'][0]['text'])
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError() from exc
        except ProviderError as exc:
            if not exc.quota:
                raise
    raise ProviderError(quota=True)


def compatible_questions(provider, prompt):
    if provider == 'groq':
        url = 'https://api.groq.com/openai/v1'
        key = os.getenv('GROQ_API_KEY')
        model = os.getenv('GROQ_MODEL') or 'llama-3.3-70b-versatile'
    elif provider == 'ollama':
        url = os.getenv('OLLAMA_BASE_URL') or 'http://localhost:11434/v1'
        key = 'ollama'
        model = os.getenv('OLLAMA_MODEL') or 'llama3.2'
    else:
        url = os.getenv('AI_BASE_URL') or 'https://models.github.ai/inference'
        key = os.getenv('GITHUB_TOKEN') or os.getenv('OPENAI_API_KEY')
        model = os.getenv('AI_MODEL') or 'openai/gpt-4o-mini'
    if not key:
        raise ProviderError()
    data = post_json(
        f"{url.rstrip('/')}/chat/completions",
        headers={'Authorization': f'Bearer {key}'},
        payload={'model': model, 'temperature': 0.7, 'max_tokens': 3072, 'messages': [
            {'role': 'system', 'content': 'You create structured quizzes. Always respond with valid JSON only.'},
            {'role': 'user', 'content': prompt},
        ]},
    )
    try:
        return parse_questions(data['choices'][0]['message']['content'])
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError() from exc


def configured_providers():
    explicit = (os.getenv('AI_PROVIDER') or '').lower()
    configured = {
        'groq': os.getenv('GROQ_API_KEY'),
        'ollama': os.getenv('OLLAMA_ENABLED') == 'true',
        'gemini': os.getenv('GEMINI_API_KEY'),
        'github': os.getenv('GITHUB_TOKEN') or os.getenv('OPENAI_API_KEY'),
    }
    if explicit:
        if explicit not in (*configured, 'openai'):
            raise APIException('Unsupported AI provider')
        return [explicit]
    return [provider for provider, enabled in configured.items() if enabled]


def generate_quiz(story, difficulty):
    result = summarize_story(story)
    summary = result['summary']
    prompt = build_prompt(summary, story, difficulty)
    for provider in configured_providers():
        try:
            questions = gemini_questions(prompt) if provider == 'gemini' else compatible_questions(provider, prompt)
            return {'summary': summary, 'questions': questions}
        except ProviderError:
            logger.warning('Quiz provider %s was unavailable or returned invalid results', provider)
    return {'summary': summary, 'questions': generate_rule_based_quiz(summary, story, difficulty)}
