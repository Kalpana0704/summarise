import cors from 'cors';
import express from 'express';
import helmet from 'helmet';
import { errorHandler } from './middleware/errorHandler.js';
import quizRoutes from './routes/quizzes.js';
import userRoutes from './routes/users.js';

export function createApp() {
  const app = express();

  app.use(helmet());
  app.use(
    cors({
      origin(origin, callback) {
        if (!origin) {
          callback(null, true);
          return;
        }
        if (/^http:\/\/localhost:\d+$/.test(origin)) {
          callback(null, true);
          return;
        }
        if (/^https:\/\/[a-z0-9-]+\.vercel\.app$/i.test(origin)) {
          callback(null, true);
          return;
        }
        const allowed = process.env.CLIENT_URL ?? 'http://localhost:5173';
        callback(null, origin === allowed);
      },
      credentials: true,
    }),
  );
  app.use(express.json({ limit: '1mb' }));

  app.get('/health', (_req, res) => {
    res.json({ status: 'ok', service: 'story-quiz-api' });
  });

  app.get('/', (_req, res) => {
    res.redirect(process.env.CLIENT_URL ?? 'http://localhost:5173');
  });

  app.use('/api/users', userRoutes);
  app.use('/api/quizzes', quizRoutes);

  app.use(errorHandler);

  return app;
}
