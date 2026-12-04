import assert from 'node:assert/strict';
import { createServer } from 'vite';

process.env.API_PROXY_TARGET = process.argv[2];
process.env.VITE_API_URL = '';

let currentToken = 'owner-test-token';
const auth = { currentUser: { getIdToken: async () => currentToken } };
globalThis.__contractAuth = auth;

const vite = await createServer({
  optimizeDeps: { noDiscovery: true, include: [] },
  server: { host: '127.0.0.1', port: 0, hmr: false, watch: null },
  plugins: [{
    name: 'firebase-auth-contract-fixture',
    enforce: 'pre',
    resolveId(id, importer) {
      if (id === './firebase' && importer?.endsWith('/src/lib/api.js')) {
        return '\0firebase-auth-contract-fixture';
      }
    },
    load(id) {
      if (id === '\0firebase-auth-contract-fixture') {
        return 'export const auth = globalThis.__contractAuth;';
      }
    },
  }],
});

const realFetch = globalThis.fetch;
try {
  await vite.listen(0);
  const origin = `http://127.0.0.1:${vite.httpServer.address().port}`;
  globalThis.fetch = (path, options) => {
    const headers = new Headers(options?.headers);
    headers.set('Connection', 'close');
    return realFetch(new URL(path, origin), { ...options, headers });
  };
  const api = await vite.ssrLoadModule('/src/lib/api.js');

  const home = await fetch('/');
  assert.equal(home.status, 200);
  assert.match(await home.text(), /\/src\/main\.jsx/);

  const unauthenticated = await fetch('/api/quizzes');
  assert.equal(unauthenticated.status, 401);
  assert.equal((await unauthenticated.json()).error, 'Missing or invalid authorization header');

  assert.equal((await api.fetchProfile()).uid, 'owner');
  await assert.rejects(api.generateQuiz('short', 'medium'), /Story must be at least 50 characters/);

  const story = 'Mara carried a lantern through the forest. At dawn she gave a silver map to the baker.';
  const quiz = await api.generateQuiz(story, 'medium', 'Contract quiz');
  assert.equal(quiz.title, 'Contract quiz');
  assert.equal(quiz.questions.length, 5);
  assert.deepEqual(await api.fetchQuizzes(), [quiz]);
  assert.deepEqual(await api.fetchQuiz(quiz.id), quiz);

  currentToken = 'other-test-token';
  await assert.rejects(api.fetchQuiz(quiz.id), /Access denied/);
  currentToken = 'owner-test-token';

  assert.deepEqual(await api.saveQuizScore(quiz.id, 4), { success: true, score: 4 });
  const profile = await api.fetchProfile();
  assert.equal(profile.quizzesCompleted, 1);
  assert.equal(profile.averageScore, 4);
  const { shareId } = await api.enableQuizShare(quiz.id);
  assert.equal(shareId, quiz.shareId);

  auth.currentUser = null;
  const sharedQuiz = await api.fetchSharedQuiz(shareId);
  assert.deepEqual(sharedQuiz.questions, quiz.questions);
  assert.equal('userId' in sharedQuiz, false);
  assert.equal('score' in sharedQuiz, false);

  auth.currentUser = { getIdToken: async () => currentToken };
  assert.deepEqual(await api.disableQuizShare(quiz.id), { isShared: false });
  await assert.rejects(api.fetchSharedQuiz(shareId), /sharing is disabled/);
  console.log('React API client completed the quiz lifecycle through Vite and Django.');
} finally {
  globalThis.fetch = realFetch;
  vite.httpServer?.closeAllConnections();
  await vite.close();
}
