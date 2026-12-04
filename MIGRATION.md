# Express to Django migration

## Implementation sequence

1. Match the React-facing routes, payloads, response fields, and status codes using Django REST Framework. Preserve the existing Firebase token and Firestore document contracts.
2. Port LLM transport and output validation. Reuse the Python summaries and rule-based quiz services. Keep the existing FastAPI model service and PDF.js browser workflow.
3. Verify API behavior, then point local development and deployment configuration to Django. Retain Express for compatibility testing and rollback.

## Component mapping

| Express component | Django equivalent |
|---|---|
| `src/index.js`, `src/app.js` | `manage.py` for development and `config.wsgi` behind Gunicorn in production. `config.settings` configures CORS and DRF. |
| `routes/users.js` | `apps.users` exposes the profile endpoint and computes stats from the user's quiz documents. |
| `routes/quizzes.js` | `apps.quizzes.urls` dispatches to class-based views. Serializers validate JSON and the repository handles Firestore queries, document serialization, and transactional ownership checks on updates. |
| `middleware/auth.js` | `core.auth.FirebaseAuthentication` verifies the Firebase ID token and presents its UID and email to the view. |
| `middleware/errorHandler.js` | `core.exceptions.storylit_exception_handler` returns the existing JSON error envelope and retains DRF headers such as `WWW-Authenticate` and `Retry-After`. Unexpected failures return a generic 500. |
| `config/firebase.js` | `core.firebase` lazily initializes Firebase Admin and provides Firestore and token verification. |
| `services/ai.js` | `apps.quizzes.services.ai` preserves the prompt and provider order, validates five questions with A–D options, and uses rule-based generation when configured providers fail. |
| `services/summarizer.js`, `extractiveSummary.js`, `ruleBasedQuiz.js` | Python services in `apps.quizzes.services`. The FastAPI endpoint remains optional. |
| Express IP limiter | DRF throttle keyed by verified Firebase UID, backed by Firestore transactions for a shared rolling-hour limit. |

The existing `users` and `quizzes` data require no backfill. Scores and share IDs remain compatible with Express. Public responses omit private owner and score fields. Firestore transactions keep a quiz's share ID stable when requests race to enable sharing. A small new `quizGenerationLimits/{uid}` document tracks generation attempts for each user. There is no application SQL database or Django-issued JWT.

## Request flow for an interview

React signs the user in with Firebase and sends that Firebase ID token to Django. DRF verifies it before assigning the request a UID. A serializer validates the body. Django uses the summary and story context to ask a provider for five questions, validates the response, and falls back to local NLP if providers fail. The Firestore repository writes the resulting document with that UID. Later calls authorize by comparing the stored owner with the verified UID. The browser still renders and scores the quiz and reads existing user data through the same API paths.

## Rollback

Restore the frontend API origin to the Express deployment. Locally, stop Django and run `npm.cmd run dev:express` from the root after installing the Express dependencies. Both backends use the same client API paths and Firestore collections. Keep the optional FastAPI endpoint and existing provider env values available to the backend being launched. Express can ignore the Django rate-limit documents.
