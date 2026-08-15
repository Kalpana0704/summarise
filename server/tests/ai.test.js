import { beforeEach, describe, expect, it, vi } from 'vitest';

const createMock = vi.fn();

vi.mock('../src/services/summarizer.js', () => ({
  summarizeStory: vi.fn(),
}));

vi.mock('../src/services/ruleBasedQuiz.js', () => ({
  generateRuleBasedQuiz: vi.fn(),
}));

vi.mock('openai', () => ({
  default: vi.fn(() => ({
    chat: {
      completions: {
        create: createMock,
      },
    },
  })),
}));

describe('generateQuizFromStory', () => {
  let summarizeStory;
  let generateRuleBasedQuiz;
  let generateQuizFromStory;

  beforeEach(async () => {
    vi.clearAllMocks();
    vi.unstubAllEnvs();
    vi.stubEnv('GROQ_API_KEY', 'test-key');
    vi.stubEnv('AI_PROVIDER', 'groq');

    ({ summarizeStory } = await import('../src/services/summarizer.js'));
    ({ generateRuleBasedQuiz } = await import('../src/services/ruleBasedQuiz.js'));
    ({ generateQuizFromStory } = await import('../src/services/ai.js'));

    summarizeStory.mockResolvedValue({
      summary: 'A concise summary of the story.',
      source: 'huggingface',
    });
    generateRuleBasedQuiz.mockReturnValue([
      {
        question: 'Fallback question?',
        options: [
          { letter: 'A', text: 'One' },
          { letter: 'B', text: 'Two' },
          { letter: 'C', text: 'Three' },
          { letter: 'D', text: 'Four' },
        ],
        correct: 'A',
      },
    ]);
  });

  it('uses HF summary and LLM MCQs when the provider succeeds', async () => {
    createMock.mockResolvedValue({
      choices: [
        {
          message: {
            content: JSON.stringify({
              questions: [
                {
                  question: 'What did Ram do?',
                  options: [
                    { letter: 'A', text: 'Helped neighbors' },
                    { letter: 'B', text: 'Left town' },
                    { letter: 'C', text: 'Slept all day' },
                    { letter: 'D', text: 'Opened a shop' },
                  ],
                  correct: 'A',
                },
              ],
            }),
          },
        },
      ],
    });

    const story = 'Ram helped his neighbors during the storm and rebuilt the bridge afterwards.';
    const result = await generateQuizFromStory(story, 'easy');

    expect(summarizeStory).toHaveBeenCalledWith(story);
    expect(createMock).toHaveBeenCalledOnce();
    expect(generateRuleBasedQuiz).not.toHaveBeenCalled();
    expect(result).toEqual({
      summary: 'A concise summary of the story.',
      questions: [
        expect.objectContaining({
          question: 'What did Ram do?',
          correct: 'A',
        }),
      ],
      generation: {
        summarySource: 'huggingface',
        quizSource: 'llm',
      },
    });
  });

  it('falls back to rule-based MCQs when the LLM quota is exhausted', async () => {
    createMock.mockRejectedValue(new Error('429 rate limit exceeded'));

    const story = 'Ram helped his neighbors during the storm and rebuilt the bridge afterwards.';
    const result = await generateQuizFromStory(story, 'medium');

    expect(generateRuleBasedQuiz).toHaveBeenCalledWith(
      'A concise summary of the story.',
      story,
      'medium',
    );
    expect(result.generation).toEqual({
      summarySource: 'huggingface',
      quizSource: 'rule-based',
    });
    expect(result.questions).toHaveLength(1);
  });

  it('tries the next configured provider when Groq quota is exhausted', async () => {
    vi.unstubAllEnvs();
    vi.stubEnv('GROQ_API_KEY', 'test-key');
    vi.stubEnv('GITHUB_TOKEN', 'gh-token');

    createMock
      .mockRejectedValueOnce(new Error('429 rate limit exceeded'))
      .mockResolvedValueOnce({
        choices: [
          {
            message: {
              content: JSON.stringify({
                questions: [
                  {
                    question: 'What is the key event?',
                    options: [
                      { letter: 'A', text: 'A key event' },
                      { letter: 'B', text: 'Nothing happened' },
                      { letter: 'C', text: 'A random detail' },
                      { letter: 'D', text: 'Unrelated event' },
                    ],
                    correct: 'A',
                  },
                ],
              }),
            },
          },
        ],
      });

    const story = 'Ram helped his neighbors during the storm and rebuilt the bridge afterwards.';
    const result = await generateQuizFromStory(story, 'medium');

    expect(createMock).toHaveBeenCalledTimes(2);
    expect(generateRuleBasedQuiz).not.toHaveBeenCalled();
    expect(result.generation).toEqual({
      summarySource: 'huggingface',
      quizSource: 'llm',
    });
  });
});
