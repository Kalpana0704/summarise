import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('./firebase', () => ({
  auth: { currentUser: { getIdToken: async () => 'test-token' } },
}));

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.resetModules();
});

describe('production Django API configuration', () => {
  it('reports an unconfigured public API URL as a configuration error', async () => {
    vi.stubEnv('PROD', true);
    vi.stubEnv('VITE_API_URL', '');
    const fetch = vi.fn();
    vi.stubGlobal('fetch', fetch);

    const { fetchSharedQuiz } = await import('./api');
    await expect(fetchSharedQuiz('share-id')).rejects.toThrow('API URL is not configured.');
    expect(fetch).not.toHaveBeenCalled();
  });

  it('sends Firebase bearer tokens to the configured origin', async () => {
    vi.stubEnv('PROD', true);
    vi.stubEnv('VITE_API_URL', 'https://api.example.test/');
    const fetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ user: { uid: 'owner' } }),
    });
    vi.stubGlobal('fetch', fetch);

    const { fetchProfile } = await import('./api');
    await expect(fetchProfile()).resolves.toEqual({ uid: 'owner' });
    expect(fetch).toHaveBeenCalledWith('https://api.example.test/api/users/me', expect.objectContaining({
      headers: expect.objectContaining({ Authorization: 'Bearer test-token' }),
    }));
  });
});
