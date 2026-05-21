# 🤖 Bob Build Prompts — Bug2PR (for IBM Bob Hackathon)

A sequenced list of prompts to type into IBM Bob (in VS Code) to rebuild
the entire Bug2PR project from scratch. Designed for the hackathon
submission — each prompt produces a meaningful chunk and the sessions
collectively constitute the "exported Bob report" the rules require.

## How to use this file

1. Open Bob in VS Code, start a **new chat per Phase** (so each
   phase becomes one Bob session you can export).
2. Copy each numbered prompt verbatim into Bob.
3. Wait for Bob to finish the changes, review the diff, accept.
4. At the end of each phase, run the smoke test in the "Verify" section.
5. After all phases, export each Bob session → upload to your submission.

**Total time estimate:** ~6–8 hours of Bob-led work + ~2 hours of testing.

---

## Phase 0 — Project Skeleton (15 min)

### Prompt 0.1 — Bootstrap the repo

```
I'm building Bug2PR — an autonomous bug-to-PR pipeline that takes an
error log, runs it through 8 specialized AI agents, and opens a real
GitHub pull request with a fix + regression test + security audit.

Set up the repo structure:
- backend/ — FastAPI + LangGraph + Python 3.11+
- frontend/ — React 18 + Vite + Tailwind
- demo_app/ — small Flask app with intentional bugs we'll use for demos

In backend/, create:
- requirements.txt (fastapi, uvicorn[standard], langchain, langgraph,
  langchain-community, langchain-ollama, google-genai, groq, chromadb,
  sentence-transformers, httpx, websockets, python-multipart, aiofiles,
  GitPython, pydantic-settings, pytest, flask)
- app/main.py — FastAPI app with CORS middleware, health endpoint,
  custom_openapi override (to handle a known Pydantic-2.13 + UploadFile
  ForwardRef issue)
- app/config.py — pydantic-settings with all env vars
- app/database.py — SQLite init with projects + risks tables
- app/__init__.py and folder structure for: agents/, graph/, routes/,
  services/, utils/

In frontend/, scaffold with Vite (`npm create vite@latest`):
- React 18, JS (not TS)
- Add: tailwindcss, axios, @tanstack/react-query, react-router-dom,
  framer-motion, lucide-react, react-syntax-highlighter, react-dropzone
- Set up tailwind.config.js with custom brand colors (brand-500: #6366f1,
  dark-900: #0f172a, dark-800: #1e293b)
- src/styles/index.css with utility classes: .glass-card, .btn-gradient,
  .btn-ghost, .input-dark, .badge, .status-dot, .nav-item

Also create .env.example files in both backend/ and frontend/.
```

### Prompt 0.2 — Add start scripts

```
Add three bash scripts in the repo root that anyone on a fresh laptop
can run to get up and running:

- start_backend.sh: creates venv on first run, installs requirements,
  warns if .env is missing keys, runs uvicorn --reload on port 8001
- start_frontend.sh: runs `npm install` on first run, then `npm run dev`
- start_all.sh: runs backend in the background and frontend in foreground,
  with a `trap` that kills the backend when Ctrl+C is pressed

Make them all executable. Add a friendly emoji header to each.
```

### Verify Phase 0
```bash
./start_backend.sh   # should boot uvicorn on 8001
curl http://127.0.0.1:8001/health
# → {"status":"healthy"}
```

---

## Phase 1 — Core Agent Pipeline (90 min)

### Prompt 1.1 — Log parser

```
In backend/app/services/log_parser.py, write a function parse_logs(raw_text)
that takes a raw stack trace (Python, JS, Java — most common formats) and
extracts:
- error_type (e.g. "AttributeError")
- error_message
- files (list of "path/to/file.py")
- line_numbers
- stack_trace (cleaned)
- severity ("ERROR" / "WARNING" / "INFO")
- file_line_pairs (list of (file, line))

Use regex. Handle "File \"x.py\", line N" Python tracebacks and "at x:N"
JS forms. Return a dict.
```

### Prompt 1.2 — The 6 base agents

```
Build 6 LangGraph agent nodes in backend/app/agents/. Each agent is a
function `<name>_node(state: dict) -> dict` that reads relevant keys from
state and adds its own. Use this provider order in every LLM-using agent:
Gemini → Groq → Ollama → rule-based fallback.

The 6 agents:

1. log_agent.py — log_analysis_node:
   Calls parse_logs() and stuffs the result into state["parsed_logs"].
   progress=15, status="log_analysis_complete"

2. localization_agent.py — error_localization_node:
   Reads parsed_logs["files"], returns existing files in the repo path.
   state["affected_files"] = [...].  progress=30

3. retrieval_agent.py — code_retrieval_node:
   Uses ChromaDB to do a semantic search over the project's code chunks.
   state["code_chunks"] = [...].  progress=50

4. rootcause_agent.py — root_cause_analysis_node:
   Builds a prompt with parsed_logs + code_chunks, asks the LLM why the
   bug happened. Output keys: root_cause, confidence_score (0-1),
   analysis_method (e.g. "gemini:gemini-2.5-flash"), preliminary_fix.
   progress=70. Include a rule-based fallback that maps known error_types
   to a static root_cause/suggested_fix/confidence.

5. fix_agent.py — fix_suggestion_node:
   Generates the patch. Use a template library keyed by error_type
   (NullPointerError, IndexError, KeyError, etc.) plus an LLM call.
   Output: suggested_fix, fix_code_snippet, fix_explanation, fix_context.
   progress=85

6. report_agent.py — bug_report_node:
   Compiles state into a structured report dict. progress=100

Important: pass thinking_config=ThinkingConfig(thinking_budget=0) to every
Gemini call so the output isn't consumed by hidden reasoning tokens.
```

### Prompt 1.3 — LangGraph wiring + executor

```
In backend/app/graph/debug_graph.py:

Define a TypedDict DebugState with all the keys the 6 agents read/write.

Build a sequential StateGraph: START → log_analysis → error_localization
→ code_retrieval → root_cause_analysis → fix_suggestion → bug_report → END.

Wrap each node with a callback wrapper that calls
state["update_callback"](agent_name, "running", progress) before the node
runs and state["update_callback"](agent_name, "completed", progress)
after.

Export async run_debug_pipeline(project_id, project_path, logs, ...) that:
- Builds initial state
- Uses asyncio.run_in_executor() to invoke the graph in a thread
  (the LangGraph nodes are sync; we want the FastAPI event loop free to
  flush WebSocket events)
- Returns the final state
```

### Prompt 1.4 — WebSocket route

```
In backend/app/routes/agent_stream_routes.py, build a ConnectionManager
(dict of project_id → list of WebSockets) with connect/disconnect/broadcast.

Expose @router.websocket("/agent-stream/{project_id}"). On connect, send
{"type": "connected", ...} and then keep the socket alive in a loop that
handles {"type": "ping"} with {"type": "pong"}.

Export `manager` as a module-level singleton for other routes to import.
```

### Verify Phase 1
```bash
curl -X POST http://127.0.0.1:8001/  # confirm routes register
# Run a quick Python import check
python -c "from app.graph.debug_graph import get_debug_graph; print(list(get_debug_graph().nodes.keys()))"
# → ['__start__', 'log_analysis', 'error_localization', ...]
```

---

## Phase 2 — Bug2PR-Specific Agents (60 min)

### Prompt 2.1 — TestWriter agent (the 7th agent)

```
Add backend/app/agents/test_writer_agent.py — the 7th agent in the
Bug2PR pipeline. It reads the proposed fix from state and generates a
regression test that proves the bug is gone.

The function test_writer_node(state) should:
- Detect the language from affected_files (.py → python, .js → javascript, etc.)
- Build a short prompt asking the LLM to generate a pytest test (max 30 lines)
  in this EXACT format:
    NAME: test_<short_name>
    FRAMEWORK: pytest
    CODE:
    ```python
    <test code>
    ```
    WHY: <one sentence>
- Try providers: Gemini → Groq → Ollama → template-based fallback
- Parse the response with regex (accept both NAME/CODE/WHY and the older
  TEST_NAME/TEST_CODE/EXPLANATION format)
- Have a template library keyed by error_type for the fallback case

Output keys: generated_test, test_name, test_framework, test_method.
progress=90
```

### Prompt 2.2 — SecurityAuditor agent (the 8th agent)

```
Add backend/app/agents/security_auditor_agent.py — the 8th agent. It
reviews the fix from state for any NEW security vulnerabilities it might
introduce, before the PR is opened.

Three layers:
1. Rule-based scan: a list of ~10 regex patterns for: hardcoded
   passwords/keys, SQL injection (string-concat queries), command
   injection (shell=True), eval/exec, pickle.loads, weak hash
   (md5/sha1), SSL verify=False, broad except: pass, open redirect,
   debug=True. Each rule has id (SEC-001…SEC-010), severity, category.
2. LLM review (Gemini → Groq → Ollama): prompt the LLM with the fix code
   and the 10 categories above; ask for VERDICT (PASS|FAIL), SEVERITY,
   FINDINGS (one per line), RECOMMENDATION.
3. Combine: if any rule-finding is high/critical, force verdict=FAIL
   regardless of what the LLM says.

Output: state["security_audit"] = {verdict, severity, findings,
rule_findings, recommendation, audit_method}. audit_passed = (verdict == PASS).
progress=95

Then update backend/app/graph/debug_graph.py to wire these two new agents
into the pipeline between fix_suggestion and bug_report. Update the
TypedDict accordingly.
```

### Verify Phase 2
```bash
python -c "from app.graph.debug_graph import get_debug_graph; print(list(get_debug_graph().nodes.keys()))"
# → should now include 'test_writer' and 'security_auditor'
```

---

## Phase 3 — GitHub PR + Sandbox + Slack (90 min)

### Prompt 3.1 — Shared LLM client helpers

```
Create backend/app/services/llm_clients.py with reusable helpers used by
all three LLM-calling agents:

- get_bob_cli() → returns the path to the `bob` binary if BOBSHELL_API_KEY
  is set and `bob --version` succeeds; else None.
- bob_complete(binary, prompt, max_tokens, temperature) → runs
  `bob --chat-mode ask --hide-intermediary-output -y -p <prompt>` via
  subprocess with BOBSHELL_API_KEY env var, timeout 90s, parses output
  with a _clean_bob_output() helper that strips ---output--- markers and
  YOLO-mode banners.
- get_gemini() + gemini_complete() — uses google-genai with
  thinking_budget=0
- get_groq() + groq_complete() — uses the groq SDK
- get_ollama() + ollama_complete() — uses langchain-ollama
- provider_tag(provider) → "bob:cli", "gemini:...", etc.

Then refactor the 3 LLM agents (rootcause, test_writer, security_auditor)
to import from this module and use the order:
Bob CLI → Gemini → Groq → Ollama → rule/template fallback.
```

### Prompt 3.2 — GitHub PR service

```
Create backend/app/services/github_pr_service.py with an async function:

  create_bug_fix_pr(state, owner=None, repo=None, target_file=None,
                    base_branch=None) → dict

It should:
1. Resolve owner/repo from args or fall back to settings.GITHUB_DEFAULT_OWNER /
   _REPO from .env
2. If GITHUB_TOKEN is missing, return {"status": "dry_run", "preview": {
   title, body, branch, fix_diff, test_diff}} so the UI can still show
   what *would* have been pushed
3. Otherwise:
   - GET the default branch HEAD sha
   - Create a new branch: bug2pr/<error-type-slug>-<timestamp>
   - PUT the fix file at target_file (defaults to affected_files[0])
   - PUT the regression test at tests/test_bug2pr_regression.py
   - POST a new PR with a rich markdown body that includes: error type,
     root cause, fix explanation, test name, confidence score, security
     audit verdict, MTTR timer
4. Return {"status": "opened", "pr_url": ..., "pr_number": ..., "branch": ...}

Use httpx.AsyncClient. Handle 404s for missing files (creating vs updating).
```

### Prompt 3.3 — Sandbox runner

```
Create backend/app/services/sandbox_runner.py with:

  run_test(test_code, framework="pytest", fix_code=None, target_module=None,
           execute=True, timeout=15, demo_key=None) → dict

Two execution paths:
1. When demo_key is set, look up the matching fixture from a
   demo_fixtures module (described next prompt) and run those self-contained
   buggy + fixed + test files via pytest in a tempdir. These ACTUALLY pass.
2. Otherwise: syntax-check the LLM-generated test, optionally execute it
   in a tempdir with the fix written as a module the test can import.

Return: {executed, passed, exit_code, stdout, stderr, elapsed_seconds,
syntax_ok, method, runner}
```

### Prompt 3.4 — Demo fixtures

```
Create backend/app/services/demo_fixtures.py with a dict DEMO_FIXTURES
keyed by 4 demo_keys: null_user, div_zero, missing_key, index_error.

Each fixture has 3 source strings:
- buggy_module: minimal Python that reproduces the bug
- fixed_module: same module with the fix applied
- test_module: pytest tests that assert:
    (a) the buggy version raises the expected exception
    (b) the fixed version does NOT
    (c) the fixed version still works for the happy path

These are what make `test_result.passed = True` reliably during demos —
without them, the LLM-generated test has no real project to import.

Expose get_fixture_files(demo_key) → ({filename: source_text}, "test_regression.py").
```

### Prompt 3.5 — Slack notifier

```
Create backend/app/services/slack_notifier.py with
async notify_bug2pr_complete(state, pr_result, webhook_url=None) → bool.

Build a Slack Block Kit payload with:
- Headline: "🤖 Bug2PR fixed `<error_type>` — PR ready for review"
- Section fields: Error / Confidence% / Time to PR / Security verdict
- PR link section (or "dry-run" note)
- Context footer with channel name

POST it to SLACK_WEBHOOK_URL via httpx. Skip silently if no webhook set.
```

### Verify Phase 3
```bash
# Should still boot
curl http://127.0.0.1:8001/health
# llm_clients import check
python -c "from app.services.llm_clients import get_gemini, get_groq, get_bob_cli; print('OK')"
```

---

## Phase 4 — Bug2PR Orchestrator + Routes (45 min)

### Prompt 4.1 — Main /bug2pr/run endpoint

```
Create backend/app/routes/bug2pr_routes.py — the headline orchestrator
that ties everything together. Register it in app/main.py with prefix
"/bug2pr" and tags=["Bug2PR"].

Endpoints:

1. GET  /bug2pr/agents — returns a static AGENT_PERSONAS list (8 agents
   with id, display_name, role, avatar emoji, color hex, order,
   progress_at). This drives the War Room UI.

2. GET  /bug2pr/inject-bug — returns the 4 DEMO_BUGS catalogue
   (null_user, div_zero, missing_key, index_error) each with key, name,
   error_type, logs (a pre-staged traceback), explanation.

3. POST /bug2pr/inject-bug — takes {"key": "..."} and returns the
   matching demo bug's logs.

4. POST /bug2pr/run — THE headline endpoint. Body:
   {logs, project_id, demo_key, github_owner, github_repo, open_pr,
   run_test, notify_slack}.

   Flow:
   a. Run run_debug_pipeline() with a WebSocket broadcaster callback that
      uses asyncio.run_coroutine_threadsafe to push agent_update events
      back to the FastAPI loop from the executor thread
   b. Optionally call run_test() (passing demo_key if set)
   c. Resolve target GitHub repo: payload override → project's saved
      github_owner/repo (look up project_id from DB) → .env defaults
   d. Optionally call create_bug_fix_pr()
   e. Stamp elapsed_seconds BEFORE PR creation so the PR body shows it
   f. Optionally call notify_bug2pr_complete()
   g. Record in an in-memory _run_history (last 100) for MTTR stats,
      capturing project_id, project_name, target_repo
   h. Broadcast "bug2pr_complete" event on the WebSocket
   i. Return everything

5. POST /bug2pr/sentry — webhook receiver that extracts a synthetic log
   from a Sentry event payload and kicks off /run asynchronously.

6. GET  /bug2pr/mttr/stats?project_id= — aggregate stats for the MTTR
   dashboard (total_runs, avg/fastest/slowest seconds, speedup vs 5h
   manual baseline, recent[]). Filterable by project_id.

7. POST /bug2pr/fix-risk — takes a single Risk Report finding (file_path,
   line_number, description, recommendation, risk_level, risk_type),
   synthesises a traceback from those fields, then reuses run_bug2pr() to
   open a PR for just that one finding. Powers the "Fix this" buttons.
```

### Verify Phase 4
```bash
# All 7 endpoints reachable
for path in /bug2pr/agents /bug2pr/inject-bug /bug2pr/mttr/stats; do
  curl -s -o /dev/null -w "$path → %{http_code}\n" http://127.0.0.1:8001$path
done

# Full pipeline run
curl -X POST http://127.0.0.1:8001/bug2pr/run \
  -H 'Content-Type: application/json' \
  -d '{"logs":"AttributeError: NoneType","demo_key":"null_user","open_pr":false,"run_test":true,"notify_slack":false}'
```

---

## Phase 5 — War Room Frontend (2 hours)

### Prompt 5.1 — API client + routes

```
In frontend/src/config/api.js, define ENDPOINTS for every backend route
(projects, upload, git, analysis, comprehensive, execution, help,
versions, bug2pr). Include WS_BASE_URL derived from VITE_API_URL.

In frontend/src/api/api.js, create axios-based client modules:
projectsApi, uploadApi, gitApi, analysisApi, comprehensiveApi, executionApi,
helpApi, versionsApi, bug2prApi.

bug2prApi should have:
  listAgents, listDemoBugs, injectBug, mttrStats (with optional projectId),
  run (payload), fixRisk (projectId, risk), updateProjectGithub (projectId, body).

In src/App.jsx, set up React Router with Layout-wrapped routes:
/war-room (default), /mttr, /projects, /projects/:projectId,
/projects/:projectId/editor, /projects/:projectId/report,
/projects/:projectId/agents.
```

### Prompt 5.2 — Layout + sidebar nav

```
In frontend/src/components/Layout.jsx, build a left sidebar nav (240px,
dark glass-card style) with sections:

- Logo at top: "Bug2PR" with Bug icon and "Autonomous bug-to-PR" subtitle
- BUG2PR section: War Room (Sparkles icon), MTTR Dashboard (TrendingUp)
- WORKSPACE: Projects (FolderOpen)
- PROJECT (only when on /projects/:id/*): Dashboard, Code Editor, Report,
  Agent Monitor
- Bottom: green "Backend connected" status pill

Use NavLink with `isActive` to apply the .nav-item-active class.
Main content area gets Framer Motion fade transitions on route change.
```

### Prompt 5.3 — The War Room page

```
Build frontend/src/pages/WarRoom.jsx — the headline UI of Bug2PR.

Layout (top to bottom):
1. Header: "War Room" title with Bug2PR badge, subtitle "Watch 8 AI
   specialists debate, fix, and ship your bug — autonomously."
   Right side: live "TIME TO PR" counter (huge gradient number, ticks up
   in 100ms intervals while running)

2. Project picker card: dropdown of all projects from /projects list,
   shows "(owner/repo)" next to project name. To the right, a "PR
   target: owner/repo" badge that links to GitHub (green if bound, amber
   ".env defaults" if not). Auto-selects most recent project with a
   github_owner.

3. Demo bug shortcut chips: 4 buttons (NoneType in user lookup, Division
   by zero, Missing dict key, Index out of range). Click → fetch
   /bug2pr/inject-bug → fill the logs textarea.

4. Log input glass-card: Terminal icon, textarea with monospace font,
   "Run Bug2PR" gradient button on the right. Disabled when no logs.

5. Two-column row:
   - Left (col-7): "AGENTS" grid — 8 agent avatar cards (24x24, emoji,
     name, status badge in top-right). Border color animates via Framer
     Motion based on status (idle/running/completed/failed). Running
     agent gets a glowing shadow + scale 1.05.
   - Right (col-5): "LIVE DEBATE" panel — stack of speech-bubble cards
     that AnimatePresence-fade-in as agents speak. Header shows "live ws"
     (green) or "simulated" (amber) badge based on WebSocket state.

6. When the pipeline finishes, a result panel below shows three stat
   cards (Security verdict / Test result / PR link), then a glass-card
   with root cause + fix code (syntax-highlighted), and the generated
   regression test in its own card.

The flow when "Run Bug2PR" is clicked:
- Generate a session id (use selectedProjectId if set, else
  Date.now() % 2147483647)
- Try to open a WebSocket to /ws/agent-stream/{sessionId} (3s timeout)
- If WS connected, agent statuses update from real ws messages
- If WS fails, fall back to a JS-side simulated progression
- POST /bug2pr/run with {logs, project_id: sessionId, demo_key,
  github_owner/repo from selected project, open_pr: true, run_test: true,
  notify_slack: true}
- Show result panel with PR link

Use framer-motion for all animations.
```

### Prompt 5.4 — MTTR Dashboard

```
Build frontend/src/pages/MTTRDashboard.jsx.

Header: "MTTR Dashboard" + subtitle "Mean time to PR — measured against
the 5-hour industry baseline." Right side: project filter dropdown
(All projects / each project) + Refresh button. Auto-refreshes every 10s.

Four stat cards row:
- Total Runs
- Avg Time to PR (formatted as s/m/h)
- Speedup % (vs 5h manual)
- Fastest (record)

Below: "Recent runs" glass-card table with columns: Error (with project
name + target repo as subtitle), Message (truncated), Time, Confidence%,
Audit verdict (color-coded), PR link.

Calls bug2prApi.mttrStats(filterProjectId).
```

### Verify Phase 5
- Open http://localhost:5173/war-room — click a demo bug → Run Bug2PR
- See WebSocket "live ws" badge, agents animate, result panel appears
- Open /mttr — see the run recorded with project name

---

## Phase 6 — Bob CLI Integration (30 min)

### Prompt 6.1 — Make Bob the primary LLM

```
Bob CLI is a subprocess: `bob --chat-mode ask --hide-intermediary-output
-y -p "<prompt>"` reads BOBSHELL_API_KEY from env. The install command
is `npm install -g bobshell`.

Wire Bob into all 3 LLM agents (rootcause, test_writer, security_auditor)
as the PRIMARY in the chain — before Gemini, Groq, Ollama, and
rule/template. So the order becomes:

  Bob CLI → Gemini → Groq → Ollama → rule/template

Use the existing llm_clients.get_bob_cli() + bob_complete() helpers.
Tag the method as "bob:cli" so the response shows which provider was
used.

Important: Bob is slower (~20-25s per call) vs Groq (~2s). For each
agent that calls Bob, set max_tokens around 768-1024 to keep response
times reasonable.

After wiring, restart the backend and verify the pipeline output shows
analysis_method: "bob:cli" / test_method: "bob:cli" / audit_method: "bob:cli".
```

### Prompt 6.2 — Bob-powered repo scanner for the Code Editor sidebar

```
The Code Editor has an "AI Error Analysis" sidebar that historically
showed rule-based findings. Make it use the LLM too.

Create backend/app/services/bob_repo_scanner.py that:
- Walks code files in the repo (max 8 files, skip node_modules/venv/etc.)
- For each file, sends the content to the LLM with a prompt asking for
  real bugs (not style nits), in this format:
    ISSUE
    LINE: <num>
    SEVERITY: <critical|high|medium|low>
    WHAT: <one sentence>
    FIX: <one sentence>
    END
- Parses findings into the same shape as the legacy risk analyzer:
  {risk_type: "AI_INSIGHT", risk_score, risk_level, file_path,
  line_number, description, recommendation}

Use Groq FIRST in this module (not Bob) — the sidebar scans every file
in the repo and Bob would take 3+ minutes. With Groq it's ~10s.
The War Room still uses Bob primary; this is the deliberate split.

Then update backend/app/services/risk_analyzer.py:
- analyze_risks() takes use_bob=True parameter (default True)
- After the existing rule-based scan, call scan_repository_with_bob()
- Merge the AI_INSIGHT findings into the risks list
- Sort by risk_score desc, save to DB
```

### Verify Phase 6
```bash
# After hitting /projects/1/analyze-risks, /comprehensive/projects/1/analysis-report
# should return risks where roughly half are tagged risk_type=AI_INSIGHT
curl http://127.0.0.1:8001/projects/1/analyze-risks -X POST | jq '.risks[0].risk_type'
```

---

## Phase 7 — Project-Aware Architecture (45 min)

### Prompt 7.1 — DB columns + URL parser

```
Add to the projects table: github_url TEXT, github_owner TEXT,
github_repo TEXT. Use ALTER TABLE ADD COLUMN inside try/except so it's
idempotent for existing DBs.

Update db.create_project() and db.update_project() to accept these
fields.

Create backend/app/utils/github_url.py with parse_github_url(url) that
accepts every common form (https://github.com/owner/repo, git@github.com:
owner/repo.git, owner/repo, etc.) and returns (owner, repo) or None.

Wire it into routes/git_routes.py clone endpoint so when a project is
created from a GitHub URL, owner/repo are auto-set.
```

### Prompt 7.2 — PATCH endpoint + Resolution priority

```
Add PATCH /projects/{id}/github to project_routes.py. Accepts
{github_url, github_owner, github_repo}. If github_url is given, parse
it; explicit owner/repo also accepted. Return the updated project.

In bug2pr_routes.run_bug2pr(), before calling create_bug_fix_pr(),
resolve the target repo with this priority:
  1. explicit github_owner/github_repo in request body
  2. project.github_owner / project.github_repo (look up project_id from DB)
  3. .env defaults

Also extend the MTTR _record_run() to capture project_id, project_name,
target_repo, and add ?project_id= filter to /bug2pr/mttr/stats.
```

### Prompt 7.3 — Frontend project picker

```
In WarRoom.jsx, fetch /projects on mount and add a dropdown at the top
that lets the user choose which project this run targets. Show the
project's "owner/repo" next to its name. Auto-select the most recent
project that has a github_owner bound.

The selected project's id becomes both the WebSocket channel AND the
project_id in the /bug2pr/run payload (so the backend uses that
project's saved repo).

Add a "PR target: owner/repo" badge in the header that links to the
actual GitHub repo (green if bound, amber ".env defaults" if not).

In MTTRDashboard.jsx, add a project filter dropdown and pass
projectId to bug2prApi.mttrStats(). Show project_name + target_repo
in each recent-run row.

On the project Dashboard (Dashboard.jsx), show "Bug2PR pushes to:
owner/repo [edit]" under the project description. The "edit" link
opens a modal that PATCHes the project's GitHub binding.
```

### Verify Phase 7
- War Room shows project picker; pick the debugging project; run pipeline
- PR lands on the project's repo (not the .env default)
- MTTR Dashboard filter narrows by project

---

## Phase 8 — "Fix this" Button (30 min)

### Prompt 8.1

```
On the Report page (frontend/src/pages/ReportPage.jsx), the RiskRow
component renders findings from /comprehensive/projects/{id}/analysis-report.

Add a "Fix this" button (Sparkles icon, small chip style) to every
RiskRow whose risk_type === "AI_INSIGHT". Clicking it:
1. Sets fixing = true on that row
2. POSTs to /bug2pr/fix-risk with {project_id, risk: {...}, open_pr:
   true, run_test: true, notify_slack: true}
3. Shows "Bob is working… (~60s)" with a spinning loader
4. On success, replaces the button with a green pill: "📤 PR #N opened →"
   (clickable, opens the PR on GitHub)
5. On dry-run, shows an amber pill: "Dry run (no GitHub token)"
6. On error, shows a red pill with the error message

Don't show the button on rule-based findings (those are mechanical and
covered by the existing Auto-Fix button).
```

### Verify Phase 8
- Open /projects/1/report
- Find an AI INSIGHT row
- Click "Fix this"
- Wait ~60s, see green PR link chip appear

---

## Phase 9 — Demo App + Docs (30 min)

### Prompt 9.1 — ShopFast demo Flask app

```
Create demo_app/shopfast.py — a single-file Flask app with 5
intentionally buggy routes:
- GET /user/<id> → AttributeError on None.username
- GET /price/<count> → ZeroDivisionError when count=0
- GET /coupon → KeyError on missing 'coupon' dict key
- GET /items/<idx> → IndexError on empty list
- GET /search → AttributeError when ?q omitted

The error handler should print the full traceback to stderr between
"======" banners so it's easy to copy/paste into the Bug2PR War Room.

Also create demo_app/README.md explaining how to run it (pip install
flask; python shopfast.py) and the bug-to-route mapping.
```

### Prompt 9.2 — Setup + PROJECT_CONTEXT.md docs

```
Write a SETUP.md at the repo root that documents:
- Prerequisites (Python 3.11+, Node 18+)
- One-shot first-time setup
- API keys (where to get each, what they do, fallback behavior)
- How to start (./start_all.sh)
- Common pitfalls (port 5173 conflicts, pytest missing, Gemini quotas)
- File tour
- How to move to another laptop

Write a PROJECT_CONTEXT.md at the repo root with rich AI context:
- What this project IS / IS NOT
- Hackathon context
- Architecture diagram (ASCII art of the 8-agent pipeline)
- Full file tour with one-line descriptions
- API Keys env-var table
- LLM chain order + the thinking_budget=0 Gemini gotcha
- The 7 Bug2PR endpoints with request body samples
- The 4 demo bugs + their fixtures
- Project-aware War Room — how PR routing works
- Important architectural decisions (LangGraph executor thread, WS
  session ID encoding, OpenAPI custom override, etc.)
- "Things NOT in scope"
- Common pitfalls
- "Things the user does NOT want"
- 90-second demo script
- Zip-to-another-laptop command
```

---

## Final Verification

```bash
# 1. Backend health
curl http://127.0.0.1:8001/health

# 2. All endpoints exposed
curl http://127.0.0.1:8001/openapi.json | jq '.paths | keys | length'
# → should be ~40

# 3. Run a real pipeline with PR + Slack
curl -X POST http://127.0.0.1:8001/bug2pr/run \
  -H 'Content-Type: application/json' \
  -d '{"logs":"...","project_id":1,"demo_key":"null_user","open_pr":true,"run_test":true,"notify_slack":true}'

# 4. Check the PR appeared on GitHub
gh pr list -R venkataCharan22/debugging
```

---

## Tips for the Hackathon Submission

1. **Export each Phase as a separate Bob session.** That's 9 distinct
   exported reports showing Bob's contribution.
2. **Don't dump this whole file into a single chat** — split it as
   suggested. Bob's quality drops with very long contexts.
3. **Push commits to a public repo as you go.** The judges can review
   real diffs that match Bob's session output.
4. **Mention IBM Bob explicitly in your PR descriptions and README** —
   "Built with IBM Bob in 9 sessions" is the headline.
5. **Demo with the War Room.** Pick the "Division by zero" demo bug,
   show the live war room, point at the PR that lands on GitHub, show
   the Slack ping arrive. That's the 90-second money shot.

Good luck. 🚀
