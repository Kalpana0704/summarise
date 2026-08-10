import { beforeEach, describe, expect, it, vi } from 'vitest';

describe('summarizeStory', () => {
  beforeEach(() => {
    vi.resetModules();
    vi.unstubAllEnvs();
  });

  it('uses the Hugging Face summarizer when configured', async () => {
    vi.stubEnv('SUMMARIZER_URL', 'http://localhost:8000');
    global.fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ summary: 'HF generated summary.' }),
    });

    const { summarizeStory } = await import('../src/services/summarizer.js');
    const result = await summarizeStory('A long enough story about Ram and his village river school.');

    expect(result).toEqual({
      summary: 'HF generated summary.',
      source: 'huggingface',
    });
    expect(global.fetch).toHaveBeenCalledWith(
      'http://localhost:8000/summarize',
      expect.objectContaining({ method: 'POST' }),
    );
  });

  it('falls back to extractive summary when the HF service fails', async () => {
    vi.stubEnv('SUMMARIZER_URL', 'http://localhost:8000');
    global.fetch = vi.fn().mockResolvedValue({
      ok: false,
      status: 503,
      json: async () => ({ detail: 'Model not loaded' }),
    });

    const { summarizeStory } = await import('../src/services/summarizer.js');
    const story = `
      Ram walked to school every day. A storm flooded the village roads.
      He helped his neighbors move to safety. The village rebuilt the bridge together.
    `;
    const result = await summarizeStory(story);

    expect(result.source).toBe('extractive');
    expect(result.summary.length).toBeGreaterThan(20);
  });
});
