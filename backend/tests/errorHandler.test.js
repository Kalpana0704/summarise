import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { errorHandler } from '../src/middleware/errorHandler.js';

function mockRes() {
  const res = {};
  res.status = (code) => {
    res.statusCode = code;
    return res;
  };
  res.json = (body) => {
    res.body = body;
    return res;
  };
  return res;
}

describe('errorHandler', () => {
  beforeEach(() => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('returns 502 for SyntaxError (bad AI JSON)', () => {
    const res = mockRes();
    errorHandler(new SyntaxError('Unexpected token'), {}, res, () => {});

    expect(res.statusCode).toBe(502);
    expect(res.body.error).toMatch(/parse AI response/i);
  });

  it('returns 500 with error message for generic errors', () => {
    const res = mockRes();
    errorHandler(new Error('Groq failed'), {}, res, () => {});

    expect(res.statusCode).toBe(500);
    expect(res.body).toEqual({ error: 'Groq failed' });
  });
});
