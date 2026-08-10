import { extractiveSummary } from './extractiveSummary.js';

const DEFAULT_TIMEOUT_MS = Number(process.env.SUMMARIZER_TIMEOUT_MS) || 120_000;

export async function summarizeStory(story) {
  const summarizerUrl = process.env.SUMMARIZER_URL?.replace(/\/$/, '');

  if (summarizerUrl) {
    try {
      const summary = await callHuggingFaceSummarizer(summarizerUrl, story);
      return { summary, source: 'huggingface' };
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Summarizer request failed';
      console.warn(`HF summarizer unavailable (${message}), using extractive fallback`);
    }
  }

  return {
    summary: extractiveSummary(story),
    source: 'extractive',
  };
}

async function callHuggingFaceSummarizer(baseUrl, story) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  try {
    const response = await fetch(`${baseUrl}/summarize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: story }),
      signal: controller.signal,
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(data.detail ?? data.error ?? `Summarizer failed (${response.status})`);
    }

    if (!data.summary || typeof data.summary !== 'string') {
      throw new Error('Summarizer returned an empty summary');
    }

    return data.summary.trim();
  } catch (err) {
    if (err instanceof Error && err.name === 'AbortError') {
      throw new Error('Summarizer request timed out');
    }
    throw err;
  } finally {
    clearTimeout(timeout);
  }
}
