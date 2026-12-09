import { describe, expect, it } from 'vitest';
import { getAuthErrorMessage } from './authErrors.js';

describe('getAuthErrorMessage', () => {
  it('maps known Firebase auth codes', () => {
    expect(getAuthErrorMessage({ code: 'auth/invalid-credential' })).toBe(
      'Invalid email or password.',
    );
    expect(getAuthErrorMessage({ code: 'auth/email-already-in-use' })).toMatch(/already exists/i);
  });

  it('falls back to Error message', () => {
    expect(getAuthErrorMessage(new Error('Network down'))).toBe('Network down');
  });

  it('returns default for unknown input', () => {
    expect(getAuthErrorMessage(null)).toBe('Authentication failed');
    expect(getAuthErrorMessage({ code: 'auth/something-new', message: 'Custom' })).toBe('Custom');
  });
});
