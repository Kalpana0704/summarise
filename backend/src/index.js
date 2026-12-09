import 'dotenv/config';
import { createApp } from './app.js';

const app = createApp();
const PORT = Number(process.env.PORT) || 5000;

const server = app.listen(PORT, () => {
  const aiProvider = process.env.GROQ_API_KEY
    ? 'Groq'
    : process.env.GEMINI_API_KEY
      ? 'Gemini'
      : process.env.OLLAMA_ENABLED === 'true'
        ? 'Ollama'
        : 'none';
  console.log(`Story Quiz API running on http://localhost:${PORT}`);
  console.log(`AI provider: ${aiProvider}`);
  console.log(`Firebase project: ${process.env.FIREBASE_PROJECT_ID ?? 'NOT SET'}`);
});

server.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    console.error(`\nPort ${PORT} is already in use.`);
    console.error('Stop the old server (Ctrl+C in its terminal), or run:');
    console.error(`  netstat -ano | findstr :${PORT}`);
    console.error('  taskkill /PID <PID> /F\n');
    process.exit(1);
  }
  throw err;
});

process.on('unhandledRejection', (err) => {
  console.error('Unhandled rejection:', err);
});

process.on('uncaughtException', (err) => {
  console.error('Uncaught exception:', err);
});
