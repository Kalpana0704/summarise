# Story Quiz

Story Quiz turns pasted stories and text-based PDFs into a summary and a five-question quiz. Signed-in users can save scores, revisit past quizzes, and enable a public quiz link.

## Stack and architecture

- React, Vite, React Router, Tailwind CSS, and PDF.js run in the browser. PDF.js extracts text from the first 25 pages of a PDF up to 10 MB and caps the text at 15,000 characters. The API receives JSON with the extracted text.
- Firebase Authentication handles email/password and Google sign-in. The React API client attaches the Firebase ID token as a bearer token.
- Django REST Framework validates requests, verifies tokens with Firebase Admin, authorizes quiz access, applies a shared Firestore-backed generation limit, and saves results. Existing `users` and `quizzes` collections are reused. Firestore rules deny direct browser access.
- Django can call the optional FastAPI/Hugging Face summarizer and then ask Groq, Ollama, Gemini, or GitHub Models for questions. Extractive summaries and rule-based quizzes are available as fallbacks.

```text
client/                         React app and Vite configuration
django-backend/
  config/                       Django settings, URLs, ASGI, WSGI
  core/                         Firebase Admin, bearer auth, rate limit, API errors
  apps/
    users/                      Profile endpoint and stats
    quizzes/                    Views, serializers, URLs, Firestore repository
      services/                 LLMs, summarizer client, NLP fallback, PDF helper
  tests/                        API and service tests
summarizer/                     Optional FastAPI Hugging Face service
server/                         Retained Express implementation and smoke client
firestore.rules                 Admin-only persistence
firestore.indexes.json          Quiz owner/date index
render.yaml                     Django Gunicorn service
```

## Run locally

Use Python 3.12 and Node.js 22. Run from the repository root in PowerShell.

```powershell
python -m venv django-backend/venv
& .\django-backend\venv\Scripts\Activate.ps1
python -m pip install -r django-backend/requirements-dev.txt
npm.cmd ci
npm.cmd ci --prefix client
if (!(Test-Path client/.env)) { Copy-Item client/.env.example client/.env }
if (!(Test-Path django-backend/.env) -and !(Test-Path server/.env)) {
    Copy-Item django-backend/.env.example django-backend/.env
}
```

Fill the Firebase settings in the local env files before signing in. If you already have a working `server/.env`, Django uses it to fill variables absent from the shell and `django-backend/.env`. Keep existing env files and use the same Firebase project on both sides. Enable Firebase Email/Password and Google sign-in and authorize your frontend domain.

```powershell
npm.cmd run dev
```

Open `http://localhost:5173`. Vite proxies `/api` to Django on port 5000. Leave `VITE_API_URL` empty in local development to use the proxy. To run them separately, use `npm.cmd run dev:server` and `npm.cmd run dev:client` in separate terminals. On macOS/Linux, use `source django-backend/venv/bin/activate` and replace `npm.cmd` with `npm`.

For Hugging Face summarization, configure `SUMMARIZER_URL=http://127.0.0.1:8000`, then install the Python model dependencies and start the three services:

```powershell
python -m pip install -r summarizer/requirements.txt
npm.cmd run dev:all
```

The summarizer loads the configured model at startup and may download model weights on the first run.

## Environment variables

| Scope | Variables |
|---|---|
| React Firebase | `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`, `VITE_FIREBASE_PROJECT_ID`, `VITE_FIREBASE_STORAGE_BUCKET`, `VITE_FIREBASE_MESSAGING_SENDER_ID`, `VITE_FIREBASE_APP_ID` |
| React API | `VITE_API_URL` is the production Django origin. Local Vite can override the proxy target with `API_PROXY_TARGET`. |
| Firebase Admin | `FIREBASE_PROJECT_ID`, `FIREBASE_CLIENT_EMAIL`, `FIREBASE_PRIVATE_KEY`. Keep the private key server-side. Literal escaped newlines are supported. |
| Django | `DJANGO_SECRET_KEY` is required with `DJANGO_DEBUG=false`. `ALLOWED_HOSTS` accepts comma-separated hosts. `CLIENT_URL` controls the root redirect and explicit CORS origin. Render's hostname is added automatically. |
| Generation | `RATE_LIMIT_MAX` defaults to 20 per Firebase UID in a rolling hour. `AI_TIMEOUT_SECONDS` defaults to 20 per provider request. `AI_PROVIDER` can select `groq`, `ollama`, `gemini`, `github`, or the existing `openai` alias. |
| Groq / Ollama | `GROQ_API_KEY`, `GROQ_MODEL`, `OLLAMA_ENABLED`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| Gemini | `GEMINI_API_KEY`, `GEMINI_MODEL` |
| GitHub / compatible API | `GITHUB_TOKEN` or `OPENAI_API_KEY`, `AI_BASE_URL`, `AI_MODEL`. Set the base URL and model explicitly when targeting an alternative OpenAI-compatible service. |
| Summarizer | `SUMMARIZER_URL`, `SUMMARIZER_TIMEOUT_MS` (default 120,000). The FastAPI service also reads `HF_SUMMARY_MODEL` and `SUMMARIZER_CHUNK_CHARS`. |

## API

Private endpoints accept `Authorization: Bearer <Firebase ID token>`. API errors return `{"error":"message"}`.

| Method | Path | Access | Result |
|---|---|---|---|
| GET | `/` | Public | 302 redirect to frontend |
| GET | `/health` | Public | 200 service status |
| GET | `/api/users/me` | Signed in | 200 `{user}` with profile and stats |
| POST | `/api/quizzes/generate` | Signed in | 201 `{quiz}`. JSON fields are `text` (50–15,000 characters), optional `difficulty` (easy, medium, hard), and optional `title` (up to 120 characters). |
| GET | `/api/quizzes` | Signed in | 200 `{quizzes}`, up to 50 newest owned quizzes |
| GET | `/api/quizzes/:id` | Owner | 200 `{quiz}` |
| PATCH | `/api/quizzes/:id/score` | Owner | 200 `{success,score}`. Send `{score}` as an integer 0–5. |
| POST | `/api/quizzes/:id/share` | Owner | 200 `{shareId,isShared}` |
| DELETE | `/api/quizzes/:id/share` | Owner | 200 `{isShared:false}` |
| GET | `/api/quizzes/share/:shareId` | Public | 200 `{quiz}` for enabled links, without owner or score fields |

Common responses include 400 for validation, 401 for invalid or missing authentication, 403 for another user's quiz, 404 for missing quizzes or disabled links, and 429 for generation limits.

## Test

```powershell
python django-backend/manage.py check
npm.cmd run test:django
npm.cmd run test:client
npm.cmd run build
npm.cmd ci --prefix server
npm.cmd run test:server
```

Django tests use mocked external service boundaries. With Node and client dependencies installed, the suite also starts local Django and Vite servers and exercises the React API module over HTTP. This contract test covers generation, ownership, score persistence, profile stats, and share enable/disable. To run it alone, run python -m pytest tests/test_react_contract.py from django-backend/. For a live smoke test, start Django on port 5000, use a Firebase test project, and run `npm.cmd run smoke --prefix server` with matching test credentials in server/.env and client/.env. The profile endpoint can create a smoke-test user profile. In the browser, sign in, generate from both pasted text and a PDF, finish a quiz, confirm the saved score in Profile, and open and disable a share link.

## Deploy

- **Firebase:** Deploy `firestore.rules` and `firestore.indexes.json` to the intended project with `firebase deploy --only firestore:rules,firestore:indexes`. Django uses Admin SDK access for the new `quizGenerationLimits` collection. No Django SQL migrations are needed.
- **Render:** `render.yaml` builds from `django-backend/` and serves Django through Gunicorn. Configure the Firebase Admin settings and frontend URL, and add optional AI provider credentials and summarizer URL in the service environment. Verify the Render service runtime and root directory before switching traffic from an existing Node service.
- **Vercel:** Use `client/` as the root and `dist/` as the build output. Configure the Firebase web variables and set `VITE_API_URL` to the Django origin. The existing SPA rewrite handles React routes.
- **Docker:** Run `docker build -t story-quiz-api django-backend`, then `docker run --rm -p 5000:5000 --mount "type=bind,source=$(Resolve-Path django-backend/.env),target=/app/.env,readonly" -e DJANGO_DEBUG=false story-quiz-api`. Supply a strong Django secret and production host settings through the environment file.

See [MIGRATION.md](MIGRATION.md) for component mapping and rollback instructions.
