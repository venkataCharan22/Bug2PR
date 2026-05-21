# Bug2PR — Setup Guide

**Move-this-project-to-any-laptop guide.** Tested on macOS (Apple Silicon).
Should work on Linux unchanged; on Windows use WSL2.

---

## 0. Prerequisites

| Tool    | Min version | Check |
|---------|-------------|-------|
| Python  | 3.11+       | `python3 --version` |
| Node.js | 18+         | `node --version` |
| npm     | 9+          | `npm --version` |
| Git     | any         | `git --version` |

If anything's missing on macOS:

```bash
brew install python@3.13 node git
```

---

## 1. One-shot setup (run this once on the new laptop)

From the project root:

```bash
# Backend
cd backend
python3 -m venv venv
source venv/bin/activate     # Windows: venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt

# Frontend
cd ../frontend
npm install
```

Total time: ~5 minutes.

---

## 2. Add your API keys

Open `backend/.env` in your editor and fill in **at minimum** the Gemini key.
Everything else is optional and degrades gracefully:

```bash
# PRIMARY LLM — IBM Bob CLI (for IBM Bob Hackathon)
# Install: npm install -g bobshell  (provides the `bob` command)
# Key from your hackathon access email
BOBSHELL_API_KEY=your_bob_key_here
BOB_CLI_PATH=bob
BOB_TIMEOUT_SECONDS=90

# FALLBACK LLM #1 — Gemini (free at https://aistudio.google.com/apikey)
GOOGLE_API_KEY=
GEMINI_MODEL=gemini-2.5-flash

# FALLBACK LLM #2 — Groq (very fast, generous free tier)
# Get a key: https://console.groq.com/keys
GROQ_API_KEY=
GROQ_MODEL=llama-3.3-70b-versatile

# OPTIONAL: real PR creation (https://github.com/settings/tokens, scope: repo)
GITHUB_TOKEN=
GITHUB_DEFAULT_OWNER=
GITHUB_DEFAULT_REPO=

# OPTIONAL: Slack notifications (https://api.slack.com/messaging/webhooks)
SLACK_WEBHOOK_URL=
SLACK_CHANNEL=#engineering

# OPTIONAL: Sentry webhook auth
SENTRY_WEBHOOK_SECRET=
```

The `frontend/.env` is already set to point at `localhost:8001`.

**LLM provider order** (each agent tries them in this sequence):

1. **IBM Bob CLI** (`BOBSHELL_API_KEY` + `bob` binary in PATH) — subprocess; primary for hackathon
2. **Gemini** (`GOOGLE_API_KEY`) — fast cloud fallback, free 15 req/min
3. **Groq** (`GROQ_API_KEY`) — very fast cloud, free tier
4. **Ollama** (local, `ollama pull gemma3`) — fully offline option
5. **Rule-based / template** — always works, no LLM needed

You can set just one. With **none** of them set, Bug2PR still runs end-to-end
with rule-based analysis — just with shorter, generic output.

**Bob CLI is slow** (~20–25s per call vs ~2s for cloud APIs). A Bug2PR run
with Bob takes ~70 seconds end-to-end; with Groq alone it takes ~10 seconds.
That's the tradeoff: showcase-mode vs practice-mode. To switch to fast mode
temporarily, comment out `BOBSHELL_API_KEY` in `.env` and restart the backend.

**Install Bob CLI:**
```bash
npm install -g bobshell
bob --version    # → 1.0.1 or similar
```

---

## 3. Start everything (recommended)

Two terminals:

```bash
# Terminal 1 — backend
./start_backend.sh

# Terminal 2 — frontend
./start_frontend.sh
```

Open **http://localhost:5173/war-room**.

That's it. Click a demo bug → hit Run → watch.

---

## 4. Manual start (if scripts don't suit you)

```bash
# Backend
cd backend
source venv/bin/activate
uvicorn app.main:app --port 8001 --host 127.0.0.1 --reload

# Frontend (separate terminal)
cd frontend
npm run dev
```

URLs:
- Web UI:   http://localhost:5173
- API:      http://localhost:8001
- API docs: http://localhost:8001/docs
- OpenAPI:  http://localhost:8001/openapi.json

---

## 5. Optional: run the ShopFast demo app

ShopFast is a tiny Flask app with 5 staged bugs you can trigger in a
real browser. Useful for live demos.

```bash
# In a third terminal
cd demo_app
python shopfast.py
```

Open http://127.0.0.1:5050 — visit any of the listed routes to trigger
a real production-style traceback. Copy it from the terminal and paste
it into the War Room.

---

## 6. Verifying the install

After both servers are running:

```bash
# Health check
curl http://127.0.0.1:8001/health
# → {"status":"healthy","version":"2.0.0"}

# List agents
curl http://127.0.0.1:8001/bug2pr/agents | python3 -m json.tool | head -20

# Run the pipeline with a demo bug
curl -X POST http://127.0.0.1:8001/bug2pr/run \
  -H 'Content-Type: application/json' \
  -d '{"logs":"bug","demo_key":"null_user","open_pr":false,"run_test":true,"notify_slack":false}'
```

Expected: `passed: true`, `method: "fixture"`, pipeline elapsed under 15s.

---

## 7. Common issues

| Symptom | Fix |
|---------|-----|
| `ModuleNotFoundError: No module named 'pytest'` in sandbox | `pip install -r requirements.txt` again |
| Frontend says "Backend disconnected" | Backend not running on `:8001` — start it first |
| Port 5173 in use | Vite will pick 5174 automatically — check console output |
| Gemini "thinking tokens exhausted" | Already fixed — `thinking_budget=0` is set globally |
| `/openapi.json` returns 500 | Fixed in this build — restart backend |
| Test result shows `passed: false` even on demo bugs | `pip install pytest` |

---

## 8. What's where (file tour)

```
AI_Debugging/
├── SETUP.md                          ← you are here
├── start_backend.sh                  ← one-line backend start
├── start_frontend.sh                 ← one-line frontend start
├── backend/
│   ├── .env                          ← your API keys (not committed)
│   ├── requirements.txt
│   ├── venv/                         ← created by pip
│   └── app/
│       ├── main.py                   ← FastAPI entry + OpenAPI fix
│       ├── config.py                 ← env-var bindings
│       ├── agents/                   ← 8 LangGraph agents
│       │   ├── log_agent.py
│       │   ├── localization_agent.py
│       │   ├── retrieval_agent.py
│       │   ├── rootcause_agent.py
│       │   ├── fix_agent.py
│       │   ├── test_writer_agent.py        ← NEW
│       │   └── security_auditor_agent.py   ← NEW
│       ├── graph/debug_graph.py      ← 8-agent pipeline wiring
│       ├── routes/
│       │   ├── bug2pr_routes.py            ← NEW — autonomous orchestrator
│       │   └── ... (10 other route modules)
│       └── services/
│           ├── github_pr_service.py        ← NEW
│           ├── sandbox_runner.py           ← NEW
│           ├── slack_notifier.py           ← NEW
│           └── demo_fixtures.py            ← NEW — 4 self-contained fixtures
├── frontend/
│   ├── .env
│   ├── package.json
│   └── src/
│       ├── App.jsx                   ← routes
│       ├── pages/
│       │   ├── WarRoom.jsx           ← NEW — headline UI
│       │   ├── MTTRDashboard.jsx     ← NEW — stats
│       │   └── ... (5 other pages)
│       └── components/Layout.jsx     ← nav
└── demo_app/
    ├── shopfast.py                   ← buggy Flask demo
    └── README.md
```

---

## 9. Moving to another laptop

1. **Source machine**: zip the `AI_Debugging/` folder *minus* `venv/` and `node_modules/`:
   ```bash
   cd ..
   zip -r bug2pr.zip AI_Debugging \
     -x "AI_Debugging/backend/venv/*" \
     -x "AI_Debugging/frontend/node_modules/*" \
     -x "AI_Debugging/backend/chroma_db/*" \
     -x "AI_Debugging/backend/uploads/*" \
     -x "AI_Debugging/backend/__pycache__/*" \
     -x "*.pyc" -x "*.DS_Store"
   ```

2. **`.env` files ARE included in the zip.** This is intentional — your API
   keys travel with the project so you don't have to re-enter them on the
   new laptop. `.gitignore` only stops files from going into git; it does
   not stop `zip` from packaging them.

   ⚠️ **Security:** the zip now contains real secrets (Gemini, Groq, GitHub
   token, Slack webhook). Treat it like a credential file:
   - ✅ Transfer over AirDrop, USB, or your own cloud storage
   - ❌ Don't email it
   - ❌ Don't drop it in a public Slack/Discord
   - ❌ Don't push it to a public repo
   - 🔁 Rotate the GitHub token after the demo if you're unsure

3. **Target machine**: unzip, then run **step 1** of this guide. Your `.env`
   is already populated — no need to re-create it.

4. (Optional) If you'd rather NOT ship secrets in the zip, exclude them:
   ```bash
   zip -r bug2pr-no-secrets.zip AI_Debugging \
     -x "AI_Debugging/backend/venv/*" \
     -x "AI_Debugging/frontend/node_modules/*" \
     -x "AI_Debugging/backend/chroma_db/*" \
     -x "AI_Debugging/backend/uploads/*" \
     -x "AI_Debugging/backend/__pycache__/*" \
     -x "AI_Debugging/backend/.env" \
     -x "AI_Debugging/frontend/.env" \
     -x "*.pyc" -x "*.DS_Store"
   ```
   You'll then need to recreate `backend/.env` on the new laptop.

Done.
