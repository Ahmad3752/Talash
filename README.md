# Talash

[![CI](https://github.com/Ahmad3752/Talash/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Ahmad3752/Talash/actions/workflows/ci.yml)

Talash reads academic and professional CVs from PDF files, extracts them into structured
data with an LLM, scores each candidate on education, research, experience and research focus,
and shows the results as a ranked list with a detailed profile per candidate.

It exists because reading CVs by hand is slow and two people rarely judge them the same way.
The scores are a consistent first look, not a hiring decision: most of each score comes from
fixed rules, but the extraction and parts of the scoring come from an LLM, so check the CV
itself before acting on a number.

## How it works

```
PDF ─► read pages ─► split into CVs ─► already scored? (Redis) ─► skip
                                              │ no
                                              ▼
                       extract data (LLM) ─► save to Postgres
                                              ▼
      education ─► research ─► experience and skills ─► topics and co-authors ─► summary
```

- One PDF can hold several CVs. A page starts a new CV when it has an email or phone number
  next to a CV keyword such as "resume", or a "Name:" label with an email. A blank page also
  ends a CV.
- A CV is identified by a fingerprint of its first 1,000 characters, so uploading it again updates the same
  candidate and does not add a second one.
- Uploads are processed one at a time in the background. The upload answers at once and the page
  follows progress through `GET /live-updates`. The queue is held in memory: a restart loses
  uploads that are still waiting, and they must be uploaded again.
- If one module fails, the others still run. That CV is not remembered as finished, so uploading
  it again scores it again.
- Scanned PDFs without selectable text are not supported.

## Scores

The overall score is the weighted sum of four modules, each out of 100 before bonuses:

| Module | Weight | What it looks at |
|---|---|---|
| Education | 25% | Degree level 25, GPA 30, institution 20, consistency 10, continuity 10, complete data 5 |
| Research | 35% | Publication quality 35, authorship 20, collaboration 15, conferences 12, supervision 8, rescaled to 100. Any book adds 5 and any patent adds 5 |
| Experience and skills | 20% | Experience out of 60 (gaps, overlaps, seniority, tenure, domain) and skill evidence out of 40 |
| Topics and co-authors | 10% | Breadth of research topics, size and spread of the co-author network |

The weights add up to 90%, so the highest possible overall score is about 90, or 93.5 with both
research bonuses.

| Grade | Overall | Education | Research | Experience |
|---|---|---|---|---|
| Top | EXCELLENT ≥ 80 | EXCELLENT ≥ 90 | EXCEPTIONAL ≥ 100, EXCELLENT ≥ 90 | STRONG ≥ 85 |
| | GOOD ≥ 65 | GOOD ≥ 75 | GOOD ≥ 77 | GOOD ≥ 70 |
| | SATISFACTORY ≥ 50 | AVERAGE ≥ 60 | SATISFACTORY ≥ 65, DEVELOPING ≥ 49 | SATISFACTORY ≥ 55 |
| Lowest | WEAK | WEAK | WEAK | WEAK |

Institutions are looked up in the QS World University Rankings 2025, journals in Scimago 2025 and
conferences in CORE. All three are in this repository. Publications are checked against Crossref,
OpenAlex and wos-journal.info while a CV is processed.

## Run it locally

You need Python 3.11, Node 22 or newer, and Docker for the database and cache.

```bash
# Database and cache
docker compose up -d

# Backend, on http://localhost:8000
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env               # then fill it in, see below
uvicorn talash.main:app --reload

# Frontend, on http://localhost:5173
cd frontend_talash
npm ci
npm run dev
```

For the containers above, use these in `.env`:

```
DATABASE_URL=postgresql://talash:talash123@localhost:5432/talash_db
REDIS_URL=redis://localhost:6379/0
```

Create the staff login and add the three lines it prints to `.env`:

```bash
python -m talash.create_login your-username
```

The tables are created when the backend starts. The API documentation is at `/docs`.

To process files without the web page: `python -m talash.runner path/to/cv.pdf` (or a folder).

## Settings

[.env.example](.env.example) lists the variables the backend reads. The important ones:

| Variable | Needed for |
|---|---|
| `DATABASE_URL` | Everything. The app does not start without it. |
| `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, `AUTH_SECRET` | Signing in. While one is missing, candidate data cannot be opened. |
| `SESSION_HOURS` | How long a sign-in lasts, 12 by default. |
| `OPENROUTER_KEY` | Reading CVs (GPT-4o mini) and rating institutions outside the QS list. |
| `LITELLM_GROQ_API_KEY1`…`5`, `LITELLM_GEMINI_API_KEY1`…`5` | Skill and topic analysis: Groq first, then Gemini, then OpenRouter. |
| `REDIS_URL` | Skipping CVs that are already scored. Uploads still work without Redis. |
| `EMAIL_USER`, `EMAIL_PASSWORD`, `SMTP_SERVER`, `SMTP_PORT` | The "Email Candidate" button. |
| `FRONTEND_URL` | The site or sites, separated by commas, that may call the API from a browser. |
| `MAX_UPLOAD_MB`, `MAX_UPLOAD_PAGES` | Upload limits, 50 MB and 500 pages by default. |
| `CV_CACHE_RESET_TOKEN` | Switching on the cache reset endpoint. |

The frontend reads `VITE_API_URL`, the address of the backend, when it is built.

## API

| Method and path | Purpose |
|---|---|
| `POST /auth/login` | Exchange the username and password for a token. |
| `POST /upload` | Upload a PDF. Returns an `upload_id` and the CVs found in it. |
| `GET /live-updates?upload_id=…` | Progress of one upload. |
| `GET /candidates` | All candidates with their summary. |
| `GET /candidates/{id}` | One candidate with every detail and score. |
| `GET /candidates/{id}/education`, `/experience`, `/skills`, `/publications` | One part of the CV. |
| `GET /candidates/{id}/scores/education`, `/research`, `/experience`, `/skills`, `/summary` | One set of scores. |
| `GET /candidates/{id}/fetch-email` | The candidate's email address. |
| `POST /candidates/{id}/send-recommendation-email` | Email the candidate their result. |
| `POST /admin/cache/cv-hashes/reset` | Forget which CVs are scored. Needs the `X-Admin-Token` header. |
| `GET /health` | State of the database and Redis. |

Everything except `/`, `/health`, the sign-in and the cache reset needs the header
`Authorization: Bearer <token>`, and answers 401 without it.

- There is one staff account. Its password is stored only as a scrypt hash.
- A token works until it expires. Signing out makes the browser forget it. To end every open
  session at once, run `python -m talash.create_login` again and replace the three settings.
- After 10 wrong passwords in a minute, sign-in is paused for everyone until the minute has passed.

## Code

```
talash/
  main.py                  the FastAPI app
  routers/, schemas.py     endpoints and response shapes
  settings.py              every environment variable
  auth.py, create_login.py the staff login and the command that sets it up
  queue_manager.py         background processing of uploads
  runner.py                the pipeline for one CV, and the command line
  cv_parsing.py            PDF text and CV boundaries
  cv_extraction.py         LLM extraction
  cv_storage.py            saving and loading a candidate
  edu_scores.py, qs_ranker.py                    education
  research_enrichment.py, research_scores.py     research
  experience_skill_score.py                      experience and skills
  tvs_ccs_score.py                               topics and co-authors
  summarizers.py           reports and the overall score
  llm_client.py            LLM providers and fallback
  db_models.py, db_connect.py, redis_cache.py, utils/email.py
frontend_talash/           React app
tests/                     backend tests
datasets/                  Scimago and CORE lists
```

## Tests

```bash
ruff check .
pytest

cd frontend_talash
npm run lint
npm test
npm run build
```

The tests replace the LLMs, the network, Redis, email and Postgres with local stand-ins, so they
need no keys and cost nothing. `tests/golden/scoring.json` records the scores of a fixed set of
candidates: if a change alters one, the test fails. When the change is intended, run
`UPDATE_GOLDEN=1 pytest tests/test_scoring_golden.py`, review the difference and say why in the commit.

## Deployment

The backend runs from the `Dockerfile` and the frontend as a static site, both described in
`render.yaml`. On a push to `main`, GitHub Actions runs the checks above and calls the backend's
Render deploy hook (the `RENDER_DEPLOY_HOOK` secret) only if they pass. Set the three sign-in variables in
Render before the first deploy that includes the login.

`requirements.txt` holds the direct dependencies and `constraints.txt` the exact version of
everything they bring in. When you change one, update both.
