# Bug2PR — AI Context File

> AI assistant: read this FIRST. It's the fastest way to get oriented.
> The user is the project owner. Treat them as the source of truth on intent.

---

## What this project IS

**Bug2PR** — an autonomous bug-to-pull-request pipeline. Paste an error log → 8 AI agents debate, locate, fix, test, and security-audit the bug → a real GitHub PR is opened and Slack is pinged. End-to-end in ~8–12 seconds.

**Tagline:** *"Bob writes your code. Bug2PR fixes it when it breaks."*

It was built on top of an older project called "AI Debugging Copilot" (still visible in some legacy filenames and the frontend `package.json` name). The directory name `AI_Debugging` is historical — the active product is **Bug2PR**.

---

## What it is NOT

- **Not** a debugger you run on local code. It analyzes logs and produces PRs to a configured GitHub repo.
- **Not** the *"Informatica → watsonx.di Migration Decision Agent"* — that's a separate IBM project that also lives on this laptop at `/Users/charan/Desktop/development/myLearning/export_powercenter/powercenter-analyzer/`. Don't confuse them. If port 5173 shows an IBM-branded migration UI, the wrong Vite is running.

---

## Hackathon context (why this exists)

Built for the **IBM Bob Hackathon** (May 15–17, 2026). Theme: *"Turn idea into impact faster"*. The plan was to rebuild Bug2PR during the hackathon using IBM Bob (the AI development partner). This local copy is the pre-built reference that proves the architecture works.

---

## Architecture in 1 minute

```
[Error log / Sentry webhook]
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│ FastAPI orchestrator  (backend/app/routes/bug2pr_routes.py) │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐    │
│  │ LangGraph 8-agent pipeline                          │    │
│  │ (backend/app/graph/debug_graph.py)                  │    │
│  │                                                     │    │
│  │ 1. Log Analyst       — parses stack trace           │    │
│  │ 2. Code Reader       — localizes file + line        │    │
│  │ 3. Code Retrieval    — ChromaDB semantic search     │    │
│  │ 4. Root Cause        — Groq/Gemini reasoning ★      │    │
│  │ 5. Fix Engineer      — writes the patch             │    │
│  │ 6. Test Writer       — Groq/Gemini generates pytest │    │
│  │ 7. Security Auditor  — 10 rules + LLM review        │    │
│  │ 8. Reporter          — opens PR, pings Slack        │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ★ LLM chain: Gemini → Groq → Ollama → rule-based           │
└─────────────────────────────────────────────────────────────┘
        │                          │                  │
        ▼                          ▼                  ▼
[WebSocket events]      [GitHub PR opened]     [Slack notification]
        │
        ▼
[React War Room UI]
```

---

## Key files (file tour for AI agents)

### Backend (Python 3.11+, FastAPI, LangGraph)

```
backend/
├── .env                          ← Credentials (gitignored, see "API Keys" below)
├── requirements.txt              ← pip deps; includes pytest + flask for sandbox
└── app/
    ├── main.py                   ← FastAPI entry. Has custom_openapi() that handles
    │                                a Pydantic-v2/UploadFile bug — DO NOT remove.
    ├── config.py                 ← Pydantic-settings: all env vars bound here
    ├── database.py               ← SQLite for projects/checkpoints
    │
    ├── graph/
    │   └── debug_graph.py        ← 8-agent LangGraph; runs in executor thread
    │                                so WebSocket broadcasts work in real time
    │
    ├── agents/                   ← Each agent is a single function: <name>_node(state)
    │   ├── log_agent.py
    │   ├── localization_agent.py
    │   ├── retrieval_agent.py
    │   ├── rootcause_agent.py    ← LLM chain: Gemini → Groq → Ollama → rule
    │   ├── fix_agent.py
    │   ├── test_writer_agent.py        ← NEW for Bug2PR
    │   ├── security_auditor_agent.py   ← NEW for Bug2PR
    │   └── report_agent.py
    │
    ├── routes/
    │   ├── bug2pr_routes.py            ← HEADLINE: orchestrates the pipeline
    │   ├── agent_stream_routes.py      ← WebSocket /ws/agent-stream/{id}
    │   ├── upload_routes.py            ← Legacy ZIP/log uploads
    │   ├── project_routes.py           ← Legacy project CRUD
    │   ├── comprehensive_analysis_routes.py
    │   ├── analysis_routes.py
    │   ├── git_routes.py
    │   ├── version_routes.py
    │   ├── execution_routes.py
    │   └── help_routes.py
    │
    └── services/
        ├── github_pr_service.py        ← NEW. Branch + commit + PR via GitHub API.
        │                                  Has dry-run mode if GITHUB_TOKEN unset.
        ├── sandbox_runner.py           ← NEW. Spawns pytest in temp dir.
        │                                  Uses demo_fixtures.py for demo bugs.
        ├── demo_fixtures.py            ← NEW. 4 self-contained buggy+fixed+test
        │                                  triplets that ACTUALLY pass when run.
        ├── slack_notifier.py           ← NEW. Block-Kit message on PR open.
        ├── llm_clients.py              ← NEW. Shared get_bob_cli / get_gemini /
        │                                  get_groq / get_ollama helpers + tags.
        ├── bob_repo_scanner.py         ← NEW. Walks the repo, asks an LLM to
        │                                  review each file, returns risk-shaped
        │                                  findings the Code Editor sidebar shows.
        │                                  ⚠ Order is Groq → Gemini → Bob HERE
        │                                  (sidebar scans every file; Bob would
        │                                  take ~3min, Groq takes ~10s total).
        │                                  War Room still uses Bob primary —
        │                                  this is the "fast scan, deep War Room"
        │                                  split.
        ├── log_parser.py               ← Regex-based stack-trace parsing
        ├── code_analyzer.py
        ├── code_fixer.py
        ├── risk_analyzer.py
        ├── vector_store.py             ← ChromaDB wrapper
        ├── embedding_service.py
        ├── repo_processor.py
        ├── git_service.py
        ├── trend_analyzer.py
        ├── version_comparator.py
        ├── multi_language_analyzer.py
        ├── custom_rule_engine.py
        ├── ai_code_reviewer.py
        ├── collaboration_service.py    ← Legacy team/workspace stuff (unused)
        ├── issue_tracker_integration.py
        ├── webhook_service.py
        ├── notification_service.py
        └── export_service.py
```

### Frontend (React 18, Vite, Tailwind)

```
frontend/
├── .env                          ← VITE_API_URL=http://localhost:8001
└── src/
    ├── App.jsx                   ← Routes. Default redirect: /war-room
    ├── api/api.js                ← Axios client. `bug2prApi` is the new namespace.
    ├── config/api.js             ← Endpoint URLs
    ├── components/
    │   └── Layout.jsx            ← Sidebar nav; "Backend connected" badge
    └── pages/
        ├── WarRoom.jsx                 ← NEW. Headline UI. Real WebSocket stream.
        ├── MTTRDashboard.jsx           ← NEW. Stats + recent runs, auto-refresh.
        ├── ProjectsPage.jsx            ← Legacy project list
        ├── Dashboard.jsx               ← Legacy
        ├── CodeEditor.jsx              ← Legacy
        ├── ReportPage.jsx              ← Legacy
        └── AgentVisualization.jsx      ← Legacy
```

### Demo + scripts

```
demo_app/
├── shopfast.py                   ← Flask app with 5 staged bugs.
│                                    Run on :5050 for live demos.
└── README.md

start_backend.sh                  ← Auto-creates venv on first run
start_frontend.sh                 ← Auto-runs npm install on first run
start_all.sh                      ← One-shot launcher; Ctrl+C kills both

SETUP.md                          ← Move-to-any-laptop guide for humans
PROJECT_CONTEXT.md                         ← This file
```

---

## API Keys (where they go, what they do)

All keys live in `backend/.env` (gitignored). With **none** set, Bug2PR still runs end-to-end via rule-based fallback — just with shorter, generic root-cause sentences. With Groq alone it works perfectly.

| Env var | Purpose | Required? |
|---------|---------|-----------|
| `BOBSHELL_API_KEY` | **IBM Bob CLI (PRIMARY)**. Requires `npm install -g bobshell`. | Required for hackathon |
| `BOB_CLI_PATH` | Binary name/path; defaults to `bob`. | Optional |
| `BOB_TIMEOUT_SECONDS` | Per-call timeout. Default 90. | Optional |
| `GOOGLE_API_KEY` | Gemini fallback. Free 20 req/day on gemini-2.5-flash. | Recommended |
| `GROQ_API_KEY`   | Groq fallback. Very fast cloud. | Recommended |
| `GITHUB_TOKEN`   | Opens real PRs. Without it → dry-run preview shown in UI. | Optional |
| `GITHUB_DEFAULT_OWNER` | e.g. `venkataCharan22` | With token |
| `GITHUB_DEFAULT_REPO`  | e.g. `debugging` | With token |
| `SLACK_WEBHOOK_URL` | Pings #engineering on PR open. Skipped if unset. | Optional |
| `SENTRY_WEBHOOK_SECRET` | HMAC-verifies incoming Sentry webhooks. | Only if using Sentry |

**LLM chain order** (each LLM agent tries):
1. **IBM Bob CLI** (subprocess: `bob -p <prompt>`) — primary for hackathon
2. Gemini (`gemini-2.5-flash`) — fast cloud fallback
3. Groq (`llama-3.3-70b-versatile`) — very fast, generous free tier
4. Ollama (`gemma3`, local) — fully offline; needs `ollama pull gemma3`
5. Rule-based / template — always works, no LLM needed

⚠️ Bob CLI runs as a subprocess, so each LLM call takes ~20–25s vs ~2s
for a cloud API. **A full Bug2PR War Room run is ~70s with Bob, ~10s
without.** This is intentional: judges watch the live debate stream and
see Bob actually thinking. For practice demos, simply remove
`BOBSHELL_API_KEY` from `.env` to fall through to Groq instantly.

The **Code Editor sidebar uses Groq first**, not Bob. The sidebar scans
every file in the repo, and Bob would take 3+ minutes for a typical small
project. With Groq primary it's ~10s. This is the deliberate "fast scan,
deep War Room" split — sidebar surfaces issues quickly; War Room runs the
slow Bob agents for the headline demo.

⚠️ Gemini has a known **thinking-token** trap. We pass `thinking_budget=0`
in every Gemini call so the output isn't consumed by hidden reasoning tokens.
**Do not remove that.**

---

## How to run

### First time (new laptop)

```bash
# 1. Install deps
./start_backend.sh      # creates venv, installs pip deps; first run ~3 min
# (Ctrl+C and run separately, OR use start_all.sh below)
./start_frontend.sh     # runs npm install; ~2 min

# 2. Fill in .env (open backend/.env in editor)

# 3. Start both
./start_all.sh          # one terminal, backend background + frontend foreground
```

### Day-to-day

```bash
./start_all.sh          # ← this is the only command you need
```

Then open **http://localhost:5173/war-room**.

⚠️ If port 5173 shows an IBM migration UI instead of Bug2PR, kill the OTHER
Vite on 5173 first (`lsof -i :5173`, then `kill <PID>`).

---

## The 7 Bug2PR endpoints

| Method | Path | What |
|--------|------|------|
| `GET`  | `/bug2pr/agents` | Persona metadata for the War Room UI (8 agents, avatars, colors) |
| `GET`  | `/bug2pr/inject-bug` | List all demo bugs |
| `POST` | `/bug2pr/inject-bug` | `{"key": "null_user"}` → returns staged log text |
| `POST` | `/bug2pr/run` | **HEADLINE.** Runs the full pipeline. See request shape below. |
| `POST` | `/bug2pr/fix-risk` | **NEW.** Take a single Risk Report finding → synthesise log → run pipeline. Powers the "Fix this" button on the Report page. |
| `POST` | `/bug2pr/sentry` | Webhook receiver — Sentry payload → triggers `/run` async |
| `GET`  | `/bug2pr/mttr/stats?project_id=N` | Aggregate stats for the MTTR Dashboard. Optional `project_id` filter. |

Plus, on the projects router:

| Method | Path | What |
|--------|------|------|
| `PATCH` | `/projects/{id}/github` | Rebind a project to a different GitHub repo. Accepts `{"github_url": "..."}` or explicit `github_owner` + `github_repo`. |

**`POST /bug2pr/run` request body:**
```json
{
  "logs": "string (required) — raw error / stack trace",
  "project_id": 1,             // optional: drives WS channel AND GitHub repo lookup
  "demo_key": "null_user",     // optional, triggers the matching pre-baked fixture
  "github_owner": "...",       // optional override (beats project's saved repo)
  "github_repo": "...",        // optional override
  "open_pr": true,
  "run_test": true,
  "notify_slack": true
}
```

**`POST /bug2pr/fix-risk` request body:**
```json
{
  "project_id": 1,
  "risk": {
    "file_path": "app/users.py",
    "line_number": 47,
    "description": "get_username crashes when user_id missing",
    "recommendation": "Add None check",
    "risk_level": "CRITICAL",
    "risk_type": "AI_INSIGHT"
  },
  "open_pr": true,
  "run_test": true,
  "notify_slack": true
}
```
Internally, this synthesises a stack trace from the risk's metadata
(file/line/description, guessed exception class) and reuses `run_bug2pr`,
so the agents see "real" input and behaviour matches a normal pipeline run.

---

## The 4 demo bugs (each has a self-contained fixture that PASSES)

Defined in `backend/app/services/demo_fixtures.py`.

| `demo_key`     | Bug                              | Tests it ships |
|----------------|----------------------------------|----------------|
| `null_user`    | `AttributeError` on None.username | 3 tests pass   |
| `div_zero`     | `ZeroDivisionError` in pricing    | 3 tests pass   |
| `missing_key`  | `KeyError` on missing dict key    | 3 tests pass   |
| `index_error`  | `IndexError` on empty list        | 4 tests pass   |

When `demo_key` is passed, the sandbox writes the fixture's `buggy.py`,
`fixed.py`, and `test_regression.py` to a temp dir, then runs pytest. This
is what makes `test_result.passed = true` reliably for demos.

---

## Project-aware War Room (how PR routing works)

```
War Room
  └─ Project dropdown selects which project is "active"
        ↓
     selectedProject.id is sent as `project_id` in POST /bug2pr/run
        ↓
  Backend `run_bug2pr` priority for GitHub repo:
     1. explicit `github_owner`/`github_repo` in request body
     2. project.github_owner / project.github_repo from DB
     3. settings.GITHUB_DEFAULT_OWNER / _REPO from .env
        ↓
  PR opens in the resolved repo
        ↓
  MTTR history records `project_id`, `project_name`, `target_repo`
        ↓
  MTTR Dashboard filter dropdown narrows by project
```

The `project_id` field doubles as the **WebSocket broadcast channel**, so
multiple browsers viewing the same project see the same agent updates.
When no project is selected, a millisecond timestamp is used so the WS
still works and the backend falls back to `.env` defaults for the PR.

To rebind a project to a different repo:
- UI: Project Dashboard → click "edit" next to "Bug2PR pushes to:"
- API: `PATCH /projects/{id}/github` with `{"github_url": "..."}`

## Important architectural decisions (read before refactoring)

1. **LangGraph runs in `loop.run_in_executor()`** — sync agents inside an
   async route, so the FastAPI event loop can flush WebSocket broadcasts
   while the pipeline runs. See `debug_graph.run_debug_pipeline`.

2. **WebSocket broadcaster uses `asyncio.run_coroutine_threadsafe`** —
   the callbacks fire from the executor thread; we capture the loop in the
   route handler. See `bug2pr_routes._make_broadcaster`.

3. **WS session id = `Date.now() % 2147483647`** — the WebSocket endpoint
   keys on `int`, so the frontend uses a millisecond timestamp clamped to
   int32 as the session id.

4. **OpenAPI `custom_openapi()` override** — there's a Pydantic-2.13 +
   FastAPI UploadFile ForwardRef incompatibility. We also fixed the root
   cause in `project_routes.attach_zip`. Both layers are needed in case the
   bug recurs.

5. **`thinking_budget=0` everywhere** — Gemini 2.5 Flash uses hidden
   reasoning tokens that consume `max_output_tokens` before generating
   any visible text. Always disabled.

6. **Demo fixtures are kept separate from LLM-generated tests** — when
   `demo_key` is set, the sandbox PREFERS the fixture (which actually
   passes) over the LLM-generated test (which can't import a real project
   from a placeholder module).

---

## Tech stack

**Backend:** FastAPI, LangGraph, LangChain, ChromaDB, SQLite, Pydantic v2,
google-genai (Gemini), groq, langchain-ollama, sentence-transformers,
httpx, websockets, pytest (for sandbox), Flask (for ShopFast demo).

**Frontend:** React 18, Vite 5, TanStack Query, Tailwind CSS, Framer Motion,
Lucide icons, React Router, Axios.

**External services:** Google Gemini API, Groq API, GitHub REST API,
Slack Incoming Webhooks, optionally Sentry, optionally Ollama (local).

---

## What's wired and proven (verified end-to-end)

- ✅ 8-agent pipeline with Bob CLI as primary LLM, Gemini/Groq/Ollama fallbacks
- ✅ Live WebSocket streaming (16+ events per run)
- ✅ Demo fixtures execute and pass via pytest
- ✅ GitHub PR creation (PRs live on `venkataCharan22/debugging`)
- ✅ Slack notifications (verified pings to `#engineering`)
- ✅ MTTR dashboard with stats + **per-project filter**
- ✅ ShopFast demo app on port 5050
- ✅ Code Editor "AI Error Analysis" sidebar uses Groq (fast scan)
  with Bob/Gemini fallbacks — findings tagged `AI_INSIGHT`
- ✅ Portable: `start_all.sh` works from a fresh clone
- ✅ **Project-aware:** War Room has a project dropdown; each project
  remembers its GitHub repo binding (`github_owner` / `github_repo`).
  PRs land in the *selected project's* repo, not the .env default.
- ✅ **"Fix this" button** on every AI INSIGHT in the Risk Report — one
  click runs the full Bug2PR pipeline against that specific finding and
  opens a PR. Inline PR-link chip appears when done.
- ✅ **GitHub binding editable** from the project Dashboard ("edit" link
  next to "Bug2PR pushes to:" opens a modal that PATCHes the project's
  github_owner/github_repo).

---

## Things NOT in scope / NOT built

These were considered and intentionally cut:

- Agent "interrupt" / pause mid-pipeline
- War Room timeline scrub / replay
- "Bob session logger" / "Built with Bob" badge (hackathon-only)
- One-click Slack merge button (Slack just notifies)
- Per-agent confidence meters (only final confidence shown)
- Multi-language test generation beyond Python (works in theory, not tested)
- Auto-fix applied to user's actual codebase (the PR adds files; reviewer applies)
- Sandbox with real project mount (only demo fixtures + placeholder modules)

---

## Common pitfalls (read these before debugging)

| Symptom | Likely cause | Fix |
|---------|--------------|-----|
| War Room shows IBM migration UI | The other Vite (PID running migration project) grabbed :5173 first | `lsof -i :5173`, kill the rogue node process, restart `./start_frontend.sh` |
| `pytest not installed` in sandbox logs | venv wasn't created with current `requirements.txt` | `cd backend && source venv/bin/activate && pip install -r requirements.txt` |
| `test_result.passed = false` even on demos | `demo_key` not being passed through | Check `bug2pr_routes.run_bug2pr` — it must read `payload["demo_key"]` and pass to `run_test` |
| All LLM agents fall through to rule/template | Gemini key invalid AND Groq key invalid | Check `/tmp/bug2pr_backend.log` for "unavailable" warnings |
| Gemini returns truncated output | `thinking_budget=0` is missing somewhere | All 3 LLM agents must use `types.GenerateContentConfig(thinking_config=ThinkingConfig(thinking_budget=0))` |
| `/openapi.json` returns 500 | A new route uses `"UploadFile"` ForwardRef as type annotation | Use real import: `from fastapi import UploadFile` and `UploadFile = File(...)` — never the string form |
| Frontend says "Backend disconnected" | Backend not on :8001 | `curl http://127.0.0.1:8001/health`, restart if needed |
| Bug2PR returns dry-run preview instead of opening PR | `GITHUB_TOKEN` missing OR `GITHUB_DEFAULT_OWNER`/`REPO` unset | Set all three in `.env`, restart backend |

---

## Things the user does NOT want (lessons from prior sessions)

- **Don't run live tests that modify the user's GitHub repo without explicit
  permission.** Saving credentials ≠ permission to act. Ask first.
- **Don't conflate this project with the IBM Informatica → watsonx.di
  migration project** at `/Users/charan/Desktop/development/myLearning/...`.
  They're different. Bug2PR lives at `/Users/charan/Desktop/projects/AI_Debugging/`.
- **Don't kill the migration project's Vite without asking first** — the user
  may be actively working on it in a parallel session.
- **Don't write long-winded summaries.** Confirm briefly and move on.
- **Don't suggest `/schedule` for any of this work** — there's no recurring
  artifact with a date attached.

---

## How to demo (in 90 seconds)

1. Open http://localhost:5173/war-room
2. Click any demo bug chip (e.g. *"Index out of range"*)
3. Hit **Run Bug2PR**
4. Narrate: *"8 agents debate live via WebSocket. Pipeline runs in ~10s."*
5. Watch the PR link appear → click it on github.com
6. Point at Slack `#engineering` for the ping
7. Open `/mttr` → show speedup vs the 5-hour industry MTTR baseline

That's the whole demo.

---

## Migrating to another laptop

```bash
# Source laptop:
cd /Users/charan/Desktop/projects
zip -r bug2pr.zip AI_Debugging \
  -x "AI_Debugging/backend/venv/*" \
  -x "AI_Debugging/frontend/node_modules/*" \
  -x "AI_Debugging/backend/chroma_db/*" \
  -x "AI_Debugging/backend/uploads/*" \
  -x "AI_Debugging/backend/__pycache__/*" \
  -x "*.pyc" -x "*.DS_Store"

# Transfer bug2pr.zip to other laptop, unzip, then:
cd AI_Debugging
./start_all.sh
```

### About `.env` and secrets

The zip command above **deliberately INCLUDES `backend/.env` and
`frontend/.env`** so the project is plug-and-play on the new laptop. The
`.gitignore` only affects git tracking — it does NOT affect `zip`.

This means the bundle contains live API keys (Gemini, Groq, GitHub token,
Slack webhook). Treat the zip like a credential file: never email, never
push to a public repo. Transfer over AirDrop / USB / private storage.

If you ever need a secrets-free zip, add `-x "AI_Debugging/backend/.env"`
and `-x "AI_Debugging/frontend/.env"` to the command. The user usually
does NOT want this — they prefer the keys ship.

---

## When in doubt

- **Read** `SETUP.md` for human-readable install steps
- **Tail** `/tmp/bug2pr_backend.log` to see what the backend is doing
- **Check** `/docs` (http://localhost:8001/docs) for live API exploration
- **Run** the verification snippet from SETUP.md step 6

---

*Last updated: 2026-05-16*
*Owner: Charan (kodelasaradhi@gmail.com)*
