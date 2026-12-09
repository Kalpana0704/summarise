import request from 'supertest';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const verifyIdToken = vi.fn();

vi.mock('../src/config/firebase.js', () => ({
  getAuth: () => ({ verifyIdToken }),
  getFirestore: () => ({
    collection: () => ({
      doc: () => ({ get: vi.fn(), set: vi.fn(), update: vi.fn() }),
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
      add: vi.fn(),
    }),
  }),
}));

vi.mock('../src/services/ai.js', () => ({
  generateQuizFromStory: vi.fn(),
}));

describe('Auth middleware on protected routes', () => {
  let app;

  beforeEach(async () => {
    vi.clearAllMocks();
    verifyIdToken.mockReset();
    const { createApp } = await import('../src/app.js');
    app = createApp();
  });

  it('returns 401 when Authorization header is missing', async () => {
    const res = await request(app).get('/api/users/me');

    expect(res.status).toBe(401);
    expect(res.body.error).toMatch(/authorization/i);
  });

  it('returns 401 when Bearer token is invalid', async () => {
    verifyIdToken.mockRejectedValue(new Error('invalid token'));

    const res = await request(app)
      .get('/api/quizzes')
      .set('Authorization', 'Bearer bad-token');

    expect(res.status).toBe(401);
    expect(res.body.error).toMatch(/invalid|expired/i);
  });

  it('returns 401 for generate without auth', async () => {
    const res = await request(app)
      .post('/api/quizzes/generate')
      .send({ text: 'a'.repeat(60), difficulty: 'easy' });

    expect(res.status).toBe(401);
  });
});
