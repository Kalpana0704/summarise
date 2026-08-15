import { summarizeStory } from './summarizer.js';
import { generateRuleBasedQuiz } from './ruleBasedQuiz.js';

const difficultyInstructions = {
  easy: 'Use simple vocabulary and straightforward questions about main events.',
  medium: 'Include questions about character motivations and key plot details.',
  hard: 'Include inference, theme, and subtle detail questions.',
};

const GEMINI_MODELS = ['gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-2.5-flash-lite'];

function buildQuizPrompt(summary, story, difficulty) {
  return `You are an educational assistant. Create exactly 5 multiple-choice questions based on the story summary below.
Use the original story only when you need extra context for harder questions.

Difficulty: ${difficulty}. ${difficultyInstructions[difficulty]}

Return ONLY valid JSON in this exact shape (no markdown, no extra text):
{
  "questions": [
    {
      "question": "Question text",
      "options": [
        { "letter": "A", "text": "Option A" },
        { "letter": "B", "text": "Option B" },
        { "letter": "C", "text": "Option C" },
        { "letter": "D", "text": "Option D" }
      ],
      "correct": "A"
    }
  ]
}

Summary:
${summary}

Original story (for context):
${story.slice(0, 4000)}`;
}

function parseQuizQuestionsJson(content) {
  const cleaned = content.replace(/```json\n?|\n?```/g, '').trim();
  const parsed = JSON.parse(cleaned);
  const questions = Array.isArray(parsed.questions) ? parsed.questions : parsed;

  if (!Array.isArray(questions) || questions.length === 0) {
    throw new Error('AI response missing questions');
  }

  return questions;
}

function isLlmFallbackError(err) {
  const message = err instanceof Error ? err.message : String(err);
  return (
    message.includes('quota')
    || message.includes('RESOURCE_EXHAUSTED')
    || message.includes('rate limit')
    || message.includes('429')
    || message.includes('403')
    || message.includes('No access to model')
    || message.includes('AI provider configured')
    || message.includes('returned an empty response')
    || message.includes('AI response missing')
    || message.includes('Failed to parse')
    || message.includes('API request failed')
    || message.includes('ECONNREFUSED')
    || message.includes('fetch failed')
    || message.includes('timeout')
  );
}

function mapProviderError(err, provider) {
  const message = err instanceof Error ? err.message : 'AI generation failed';

  if (message.includes('quota') || message.includes('RESOURCE_EXHAUSTED')) {
    return new Error('AI quota exceeded');
  }

  if (message.includes('ECONNREFUSED') && provider === 'ollama') {
    return new Error('Ollama is not running');
  }

  if (message.includes('403') || message.includes('No access to model')) {
    return new Error('AI access denied for this provider');
  }

  return err;
}

async function generateWithOpenAICompatible({ baseURL, apiKey, model, summary, story, difficulty, label }) {
  const { default: OpenAI } = await import('openai');

  const client = new OpenAI({ baseURL, apiKey: apiKey || 'ollama' });

  console.log(`Using ${label} model for MCQs: ${model}`);

  const response = await client.chat.completions.create({
    model,
    messages: [
      {
        role: 'system',
        content: 'You create structured quizzes. Always respond with valid JSON only.',
      },
      { role: 'user', content: buildQuizPrompt(summary, story, difficulty) },
    ],
    temperature: 0.7,
    max_tokens: 3072,
  });

  const content = response.choices[0]?.message?.content;
  if (!content) {
    throw new Error(`${label} returned an empty response`);
  }

  return parseQuizQuestionsJson(content);
}

async function generateWithGroq(summary, story, difficulty) {
  return generateWithOpenAICompatible({
    baseURL: 'https://api.groq.com/openai/v1',
    apiKey: process.env.GROQ_API_KEY,
    model: process.env.GROQ_MODEL ?? 'llama-3.3-70b-versatile',
    summary,
    story,
    difficulty,
    label: 'Groq',
  });
}

async function generateWithOllama(summary, story, difficulty) {
  return generateWithOpenAICompatible({
    baseURL: process.env.OLLAMA_BASE_URL ?? 'http://localhost:11434/v1',
    apiKey: 'ollama',
    model: process.env.OLLAMA_MODEL ?? 'llama3.2',
    summary,
    story,
    difficulty,
    label: 'Ollama',
  });
}

async function callGeminiModel(apiKey, model, prompt) {
  const response = await fetch(
    `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent?key=${apiKey}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        contents: [{ parts: [{ text: prompt }] }],
        generationConfig: { temperature: 0.7, maxOutputTokens: 3072 },
      }),
    },
  );

  const data = await response.json();
  if (!response.ok) {
    const err = new Error(data.error?.message ?? 'Gemini API request failed');
    err.isQuota =
      data.error?.message?.includes('quota') || data.error?.status === 'RESOURCE_EXHAUSTED';
    throw err;
  }

  const content = data.candidates?.[0]?.content?.parts?.[0]?.text;
  if (!content) {
    throw new Error('Gemini returned an empty response');
  }

  return parseQuizQuestionsJson(content);
}

async function generateWithGemini(summary, story, difficulty) {
  const apiKey = process.env.GEMINI_API_KEY;
  const prompt = buildQuizPrompt(summary, story, difficulty);

  const preferred = process.env.GEMINI_MODEL;
  const models = preferred
    ? [preferred, ...GEMINI_MODELS.filter((m) => m !== preferred)]
    : GEMINI_MODELS;

  let lastError;

  for (const model of models) {
    try {
      console.log(`Trying Gemini model for MCQs: ${model}`);
      return await callGeminiModel(apiKey, model, prompt);
    } catch (err) {
      lastError = err;
      if (err.isQuota) {
        console.warn(`Model ${model} quota exceeded, trying next...`);
        continue;
      }
      throw err;
    }
  }

  throw lastError ?? new Error('All Gemini models failed');
}

async function generateWithGitHub(summary, story, difficulty) {
  return generateWithOpenAICompatible({
    baseURL: process.env.AI_BASE_URL ?? 'https://models.github.ai/inference',
    apiKey: process.env.GITHUB_TOKEN || process.env.OPENAI_API_KEY,
    model: process.env.AI_MODEL ?? 'openai/gpt-4o-mini',
    summary,
    story,
    difficulty,
    label: 'GitHub Models',
  });
}

function getConfiguredProviders() {
  const explicit = process.env.AI_PROVIDER?.toLowerCase();
  if (explicit) return [explicit];

  const configured = [];

  if (process.env.GROQ_API_KEY) configured.push('groq');
  if (process.env.OLLAMA_ENABLED === 'true') configured.push('ollama');
  if (process.env.GEMINI_API_KEY) configured.push('gemini');
  if (process.env.GITHUB_TOKEN || process.env.OPENAI_API_KEY) configured.push('github');

  return configured;
}

const providers = {
  groq: generateWithGroq,
  ollama: generateWithOllama,
  gemini: generateWithGemini,
  github: generateWithGitHub,
  openai: generateWithGitHub,
};

export async function generateMcqsFromSummary(summary, story, difficulty = 'medium') {
  const providersToTry = getConfiguredProviders();
  const explicitProvider = process.env.AI_PROVIDER?.toLowerCase();

  if (providersToTry.length === 0) {
    throw new Error(
      'No AI provider configured. Add GROQ_API_KEY (free at console.groq.com) to server/.env',
    );
  }

  let lastError = null;

  for (let i = 0; i < providersToTry.length; i += 1) {
    const provider = providersToTry[i];

    if (!providers[provider]) {
      throw new Error(`Unsupported AI provider: ${provider}`);
    }

    try {
      return await providers[provider](summary, story, difficulty);
    } catch (err) {
      lastError = err;
      const isRetryable = isLlmFallbackError(err);
      const hasNextProvider = i < providersToTry.length - 1;

      if (!explicitProvider && isRetryable && hasNextProvider) {
        console.warn(
          `AI provider ${provider} failed (${err instanceof Error ? err.message : err}), trying next configured provider...`,
        );
        continue;
      }

      throw mapProviderError(err, provider);
    }
  }

  throw mapProviderError(lastError ?? new Error('AI generation failed'), providersToTry[providersToTry.length - 1]);
}

export async function generateQuizFromStory(story, difficulty = 'medium') {
  const { summary, source: summarySource } = await summarizeStory(story);

  try {
    const questions = await generateMcqsFromSummary(summary, story, difficulty);
    return {
      summary,
      questions,
      generation: {
        summarySource,
        quizSource: 'llm',
      },
    };
  } catch (err) {
    if (!isLlmFallbackError(err)) {
      throw err;
    }

    console.warn(
      'LLM quiz generation failed, using rule-based fallback:',
      err instanceof Error ? err.message : err,
    );

    return {
      summary,
      questions: generateRuleBasedQuiz(summary, story, difficulty),
      generation: {
        summarySource,
        quizSource: 'rule-based',
      },
    };
  }
}
