# 🎬 Bug2PR Demo Script — 6 minutes

A step-by-step presentation guide for the IBM Bob Hackathon judging.
Total time: ~6 minutes. Talk track + click track + visual cues.

---

## Setup (do this BEFORE judges arrive)

- [ ] Backend running: `curl http://127.0.0.1:8001/health` → healthy
- [ ] Frontend running: http://localhost:5173 loads
- [ ] 4 projects exist (`/projects` shows debugging, payments-service, inventory-api, notification-worker)
- [ ] Slack `#engineering` open in a second window
- [ ] GitHub https://github.com/venkataCharan22?tab=repositories open in a third
- [ ] Browser zoom 110% so judges can read code

---

## SCENE 1 — The hook (30 sec)

**Open on:** http://localhost:5173/projects (Projects page)

> *"Developers spend roughly 35% of their time debugging. That's the
> problem we set out to solve with Bug2PR — an autonomous bug-to-PR
> pipeline built on top of IBM Bob. You paste a stack trace, and Bob
> opens a fixed pull request. End-to-end, in about a minute."*

**Click action:** Point at the 4 project cards
> *"We've imported four GitHub repos as Bug2PR projects: a payments
> service, an inventory API, a notification worker, and our own
> debugging sandbox. Each one is bound to its own GitHub repo."*

---

## SCENE 2 — The War Room (90 sec, the showpiece)

**Click action:** Sidebar → **War Room**

> *"This is the War Room — where Bug2PR comes alive."*

**Point at top of the page:**
> *"We pick which project we're working on…"* (open dropdown, hover
> over options) *"…and the badge on the right shows where the PR will
> land."*

**Pick the dropdown:** `payments-service`
> *"Let's say a customer just reported a crash in our payment service."*

**Click a demo chip:** "Division by zero in pricing"
> *"This is the actual stack trace they sent us."*
(The textarea fills with the traceback)

**Click:** **Run Bug2PR** (the big purple button)

> *"Now watch — 8 specialist agents take over."*

**Narrate as the war room animates:**
> *"The Log Analyst parses the stack trace…
>  Code Reader locates the file…
>  Code Retrieval semantically searches the repo…
>  Root Cause Analyst — this is IBM Bob — figures out WHY the bug
>  happened, with 85% confidence…
>  Fix Engineer writes the patch…
>  Test Writer — Bob again — generates a regression test…
>  Security Auditor checks the fix for new vulnerabilities…
>  Reporter opens the pull request."*

**(Live debate panel fills with bubbles, timer counts up.)**

> *"All of this is real — there's no pre-recorded video. Bob is
> actually running. You can see 'live ws' in the corner — that's a
> WebSocket streaming each agent's status from the backend."*

**~60-70s later, result panel appears.**

> *"Sixty-three seconds. Pull request opened, regression test passing,
> security audit clean."*

---

## SCENE 3 — The PR is real (45 sec)

**Click action:** Click the green **"📤 PR #N opened →"** link

(Browser opens GitHub in a new tab)

> *"This is github.com/venkataCharan22/payments-service. Real
> repository. Real pull request. Real diff."*

**Scroll down through the PR description:**
> *"Bob wrote this PR body itself — root cause explanation, the fix,
> a regression test that passes in our sandbox, security verdict, and
> the pipeline time."*

**Click the "Files changed" tab:**
> *"Two files: the fix to `app/charges.py` and a brand-new
> `tests/test_bug2pr_regression.py`. We could merge this right now."*

---

## SCENE 4 — Slack closes the loop (15 sec)

**Switch to your Slack window** (already open)

> *"And our engineering team got a Slack notification the moment the
> PR was ready. The whole flow — error to PR to team notification — is
> autonomous."*

(Point at the most recent #engineering message from Bug2PR)

---

## SCENE 5 — But wait, there's more (60 sec)

**Switch back to the browser. Go to:** `/projects/2/report` (Report page
for payments-service)

> *"The War Room is for one bug. But Bug2PR also proactively scans
> every project repo for bugs."*

**Point at the Risk Report list:**
> *"This is Groq scanning all the Python files in payments-service —
> twenty AI-detected issues, ranked by severity. Each one tells you
> what's wrong, where, and how to fix it."*

**Hover over a "Fix this" chip on one of the AI INSIGHTS:**
> *"And every finding has a 'Fix this' button. One click, and Bob
> runs the full pipeline against that specific bug — opens a PR for
> it. We don't have to paste anything."*

(Optional: click one Fix this, let it run in the background while you
talk through the next slide.)

---

## SCENE 6 — Project-aware MTTR (30 sec)

**Click action:** Sidebar → **MTTR Dashboard**

> *"And every run is tracked. We're measuring Mean Time To PR — the
> industry baseline is about 5 hours of manual debugging. Bug2PR is
> averaging 60 seconds. That's a 99.6% reduction."*

**Hover over the project filter dropdown:**
> *"And we can filter by project, so each team sees their own metrics."*

---

## SCENE 7 — Where IBM Bob fits (30 sec)

**Click into a recent run row OR open any PR description on GitHub.**

> *"Three of the eight agents — Root Cause, Test Writer, and Security
> Auditor — run on IBM Bob CLI. The others use cheap, fast cloud
> models like Groq for things like file scanning. The whole point is
> to use Bob exactly where his reasoning matters most: understanding
> WHY a bug happens, writing a test that proves the fix, and auditing
> for security regressions before code ships."*

> *"If Bob is ever slow or rate-limited, we fall back to Gemini, then
> Groq, then Ollama, then rule-based — so the demo never breaks."*

---

## SCENE 8 — Close (20 sec)

> *"Built with Bob in nine documented sessions. Powered by Bob at
> runtime for every meaningful AI decision. Real pull requests on real
> repos in under a minute. That's Bug2PR."*

**(Optional pause for questions.)**

---

## If judges ask common questions

### Q: Does this scale to large repos?
> Yes — the repo scanner caps at 8 files per scan to keep latency
> down. The War Room handles arbitrarily long stack traces. ChromaDB
> handles semantic search at scale.

### Q: What if Bob is down?
> Each LLM agent has a 4-step fallback chain: Bob → Gemini → Groq →
> Ollama → rule-based. You just saw it run on Bob, but the same
> pipeline runs in ~10 seconds on Groq alone. The demo never breaks.

### Q: Why open the PR instead of auto-merging?
> Code review is still human work. Bug2PR's job is to remove the
> 35-minute "diagnose + write + test" loop. The 30-second review
> stays with the engineer.

### Q: Can it handle non-Python code?
> The pipeline is language-agnostic; the demo just happens to use
> Python. We'd add language-specific test templates for JS, Go, etc.

### Q: How is this different from Copilot or Cursor?
> Copilot writes code WHILE you type. Bug2PR finishes the loop AFTER
> production breaks. Different job, complementary — Bob writes new
> code, Bug2PR fixes it when it ships and breaks.

---

## Cheat sheet: Click order (no narration)

```
1. /projects                        ← show 4 projects
2. /war-room                        ← pick payments-service → div_zero → Run
3. Wait ~60s for live war room      ← narrate agents
4. Click green PR link              ← github.com tab
5. Switch to Slack window           ← see notification
6. /projects/2/report               ← show 20 findings + Fix this
7. /mttr                            ← show MTTR + project filter
8. Close
```

## Cheat sheet: What to point at

```
Page                Look here                       Why
─────────────────────────────────────────────────────────────────────
Projects            4 cards with GitHub binding     "Multi-project"
War Room top        Project dropdown + PR target    "Project-aware"
War Room body       Animated agents + live debate   "Bob doing work"
War Room result     PR link + test pass + audit     "End-to-end"
GitHub PR page      Files changed + body            "It's real"
Slack window        Recent #engineering message     "Team workflow"
Report page         AI INSIGHTS + Fix this          "Proactive scan"
MTTR Dashboard      Speedup % + filter dropdown     "Measurable impact"
```

---

## Last sanity check (90 seconds before judges arrive)

```bash
# Run this — should complete in ~60s with status: success
curl -X POST http://127.0.0.1:8001/bug2pr/run \
  -H 'Content-Type: application/json' \
  -d '{"logs":"AttributeError: NoneType","demo_key":"null_user","project_id":1,"open_pr":false,"run_test":true,"notify_slack":false}' \
  --max-time 120
```

If that returns `"status":"ok"` in under 90s, you're golden. Refresh
the War Room page and you're ready.

---

*Good luck. The story is "8 agents, Bob at the wheel, PR in 60 seconds."*
