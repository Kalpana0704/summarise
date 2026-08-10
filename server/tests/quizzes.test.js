import request from 'supertest';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const verifyIdToken = vi.fn();
const addQuiz = vi.fn();
const getQuizDoc = vi.fn();
const updateQuiz = vi.fn();

vi.mock('../src/config/firebase.js', () => ({
  getAuth: () => ({ verifyIdToken }),
  getFirestore: () => ({
    collection: (name) => {
      if (name === 'quizzes') {
        return {
          add: addQuiz,
          doc: () => ({
            get: getQuizDoc,
            update: updateQuiz,
          }),
          where: () => ({
            orderBy: () => ({
              limit: () => ({
                get: vi.fn().mockResolvedValue({ docs: [], empty: true }),
              }),
            }),
            limit: () => ({
              get: vi.fn().mockResolvedValue({ docs: [], empty: true }),
            }),
            get: vi.fn().mockResolvedValue({ docs: [], empty: true }),
          }),
        };
      }
      return {
        doc: () => ({
          get: vi.fn().mockResolvedValue({ exists: true, data: () => ({ displayName: 'test' }) }),
          set: vi.fn(),
        }),
        where: () => ({
          get: vi.fn().mockResolvedValue({ docs: [] }),
        }),
      };
    },
  }),
}));

vi.mock('../src/services/ai.js', () => ({
  generateQuizFromStory: vi.fn(),
}));

describe('Quiz routes', () => {
  let app;
  let generateQuizFromStory;

  beforeEach(async () => {
    vi.clearAllMocks();
    verifyIdToken.mockResolvedValue({ uid: 'user-1', email: 'test@example.com' });
    addQuiz.mockResolvedValue({ id: 'quiz-1' });
    updateQuiz.mockResolvedValue(undefined);

    ({ generateQuizFromStory } = await import('../src/services/ai.js'));
    generateQuizFromStory.mockResolvedValue({
      summary: 'A short summary of the story.',
      questions: [
        {
          question: 'What happened?',
          options: [
            { letter: 'A', text: 'One' },
            { letter: 'B', text: 'Two' },
            { letter: 'C', text: 'Three' },
            { letter: 'D', text: 'Four' },
          ],
          correct: 'A',
        },
      ],
    });

    const { createApp } = await import('../src/app.js');
    app = createApp();
  });

  it('rejects generate when story is too short', async () => {
    const res = await request(app)
      .post('/api/quizzes/generate')
      .set('Authorization', 'Bearer valid-token')
      .send({ text: 'too short', difficulty: 'easy' });

    expect(res.status).toBe(400);
    expect(res.body.error).toMatch(/50 characters/i);
    expect(generateQuizFromStory).not.toHaveBeenCalled();
  });

  it('generates and saves a quiz for authenticated users', async () => {
    const story = 'Reading books is one of the best habits a person can develop every day.';

    const res = await request(app)
      .post('/api/quizzes/generate')
      .set('Authorization', 'Bearer valid-token')
      .send({ text: story, difficulty: 'medium' });

    expect(res.status).toBe(201);
    expect(res.body.quiz).toMatchObject({
      id: 'quiz-1',
      userId: 'user-1',
      difficulty: 'medium',
      summary: 'A short summary of the story.',
      isShared: false,
    });
    expect(res.body.quiz.questions).toHaveLength(1);
    expect(generateQuizFromStory).toHaveBeenCalledWith(story, 'medium');
    expect(addQuiz).toHaveBeenCalledOnce();
  });

  it('returns 403 when updating score on another user quiz', async () => {
    getQuizDoc.mockResolvedValue({
      exists: true,
      data: () => ({ userId: 'someone-else', score: null }),
    });

    const res = await request(app)
      .patch('/api/quizzes/quiz-1/score')
      .set('Authorization', 'Bearer valid-token')
      .send({ score: 3 });

    expect(res.status).toBe(403);
    expect(res.body.error).toMatch(/access denied/i);
    expect(updateQuiz).not.toHaveBeenCalled();
  });

  it('saves score for the quiz owner', async () => {
    getQuizDoc.mockResolvedValue({
      exists: true,
      data: () => ({ userId: 'user-1', score: null }),
    });

    const res = await request(app)
      .patch('/api/quizzes/quiz-1/score')
      .set('Authorization', 'Bearer valid-token')
      .send({ score: 4 });

    expect(res.status).toBe(200);
    expect(res.body).toEqual({ success: true, score: 4 });
    expect(updateQuiz).toHaveBeenCalledWith(
      expect.objectContaining({ score: 4, completedAt: expect.any(Date) }),
    );
  });

  it('returns 404 for shared quiz when sharing is disabled', async () => {
    const res = await request(app).get('/api/quizzes/share/missing-share-id');

    expect(res.status).toBe(404);
    expect(res.body.error).toMatch(/not found|disabled/i);
  });
});
