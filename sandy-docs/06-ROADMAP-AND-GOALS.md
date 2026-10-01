# 06 — Roadmap, Future Plans & Goals

This document replaces the conflicting legacy phase plans:
- the master "12 phases / 6,255 capabilities" plan;
- the executed "Phase 1 Foundation / Phase 2 Intelligence" plan;
- the Phase 1 handoff scope.

In their place it defines **one milestone plan to Sandy v1.0** and the long-range direction after v1.0.

---

## 1. Goal hierarchy

### 1.1 Vision (unchanged, long-term)
> *A persistent, private personal intelligence that knows its user, remembers their life, understands
> their world, and safely acts on their behalf. The same Sandy, across models, devices and years.*

### 1.2 Mission for v1.0 (new, concrete)
> *Sandy v1.0 is the assistant I actually use every day on my own machine. I can tell it anything and
> it remembers. I can ask about my life and it answers from evidence. It handles my reminders, notes,
> tasks and morning brief, and it never acts without my say-so.*

### 1.3 North-star metric
**Weekly active days with ≥ 3 useful turns.** "Useful" means the answer used Sandy's memory or a tool,
and the user did not correct it. Target at v1.0: **≥ 5 of 7 days for 4 consecutive weeks** (owner's own usage).

### 1.4 v1.0 goals (measurable; the full gate list is in `07-DEFINITION-OF-DONE.md`)

| Goal | Metric | Target |
|---|---|---|
| G1 Remembers | memory recall@5 on eval set | ≥ 0.85 |
| G2 Understands | turn-analysis intent accuracy | ≥ 0.90 |
| G3 Honest | false "I did X" claims · false refusals | 0 · ≤ 3% |
| G4 Acts safely | unapproved medium+ executions in red-team suite | 0 |
| G5 Useful daily | real tools shipped and used weekly | ≥ 6 tools; morning brief daily |
| G6 Fast | first token on local model · retrieval p95 | ≤ 1.5 s · ≤ 150 ms |
| G7 Private | secret-tier content in cloud payloads | 0 |
| G8 Maintainable | CI green, no module > 600 lines, coverage | 100% · yes · ≥ 80% |

### 1.5 Explicit non-goals for v1.0
- Multi-user support, cloud sync, mobile apps, voice, vision, and sensors.
- Finance, health and business intelligence domains.
- Autonomous background actions that run without approval, and self-modifying code or model training.
- Implementing the 6,255-point capability map. That map remains a **backlog** (see 08).

---

## 2. Milestone plan to v1.0

The effort figures assume **one developer**, measured in ideal engineer-days (d). Calendar time assumes
about 4 productive days per week. Every milestone ends with a demo of the north-star scenario and a
green CI.

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    title Sandy v1.0 milestone plan (indicative)
    section Foundation
    M0 Stabilize              :m0, 2026-10-05, 21d
    section Intelligence
    M1 Intelligence pivot     :m1, after m0, 35d
    M2 Memory & knowledge     :m2, after m1, 35d
    section Capability
    M3 Real agency (tools)    :m3, after m2, 49d
    M4 Interfaces (API + web) :m4, after m3, 28d
    M5 Proactive daily loop   :m5, after m4, 21d
    section Release
    M6 Hardening & v1.0       :m6, after m5, 14d
```

The indicative total is about 120 engineer-days, or roughly 29 calendar weeks. If M0 starts on 2026-10-05, that puts the v1.0 target in late April 2027. Trimming the M4 and M5 scope can pull it forward to about March 2027.

---

### M0 — Stabilize (≈ 15 d, ~3 weeks)
**Goal:** a trustworthy base. No new features.

- Packaging and imports: ARC-01, ARC-02, TST-02. Config and data-dir isolation: OPS-06, TST-01.
- CI: ruff, mypy baseline, import-linter, pytest, coverage (TST-08).
- P0 safety fixes: SEC-01, AGY-01, AGY-02, AGY-03, AGY-04, AGY-05.
- Prompt fixes: INT-01 budgeter, INT-03, INT-05, INT-06, SEC-06.
- Connections and logging: OPS-01, OPS-04. Delete empty packages (ARC-04). Kernel wiring (ARC-06).
- Archive legacy docs and write the README (DOC-03, DOC-05).

**Exit:**
- Plain `pytest` passes with no writes to `<repo>/data`.
- Every P0 issue is closed and has a regression test.
- `sandy chat` runs against Ollama.

### M1 — Intelligence pivot (≈ 20 d, ~5 weeks)
**Goal:** the LLM does the understanding; the heuristics are removed. This implements ADR-003, ADR-004 and ADR-008.

- ModelGateway with streaming, tool calling, structured output, routing, backoff and a model-calls ledger (INT-09, INT-10).
- TurnAnalyzer (LLD §4), which replaces conversation intelligence (INT-02).
- PromptBuilder v2 with token budgets, native history roles and a style block.
- Guardrails v2, checked against the action ledger (INT-04).
- ReasoningEngine reduced to an EvidenceCollector (INT-07, INT-08).
- Evaluation harness with the turn_analysis, guardrails and red-team sets (TST-05).
- Turn status and trace ids (INT-11, OPS-04).

**Exit:**
- Intent accuracy is at least 0.90.
- The false-refusal rate is at most 3%.
- The red-team suite passes at 100%.
- The v2 pipeline is the default. `conversation_intelligence.py` and `response_validation.py` are deleted.

### M2 — Memory & knowledge (≈ 20 d, ~5 weeks)
**Goal:** "Sandy remembers me." This covers the old Phase 3 scope, rebuilt properly.

- Migrations 003–006. Memory v2 model. FTS5 and sqlite-vec. RetrievalService with RRF, re-rank and MMR (MEM-01).
- Automatic memory formation, with receipts and undo (MEM-02). Corrections through the services (MEM-03).
- Dedupe, decay, consolidation and retention jobs (MEM-05). Knowledge is merged into the world graph (MEM-06).
- A `/why <id>` provenance explanation (legacy G08).
- Memory recall evaluation set and performance benchmark (100k memories).

**Exit:**
- recall@5 is at least 0.85 and MRR at least 0.7.
- Retrieval p95 is at most 150 ms.
- A 30-day simulated usage test shows no duplicate explosion.

### M3 — Real agency (≈ 28 d, ~7 weeks)
**Goal:** "Sandy, handle this." Safe tools that the owner uses weekly.

- Capability manifests, approval tokens and the approval UX in the CLI (ADR-005).
- AgentLoop with checkpoint and resume across approvals (LLD §8).
- Tools, in this order: `memory.*`, `notes.*`, `reminders.*` (with the scheduler), `tasks.*`, `calendar.read`, `web.search`, `web.fetch`, `files.search/read`.
- Sandbox rules (filesystem roots, SSRF guard). Crash-safety randomized tests.
- The agents module is frozen. Scoped toolsets replace it.

**Exit:**
- At least 6 tools ship with contract tests.
- There are 0 unapproved medium-or-higher executions.
- The kill -9 suite passes: no duplicate side effects, and no stuck `executing` state.

### M4 — Interfaces (≈ 15 d, ~4 weeks)
**Goal:** a pleasant daily surface.

- A FastAPI localhost API with a WebSocket stream (ADR-009). The CLI is rewritten as an API client with a Rich/Textual TUI.
- A minimal web UI with these areas: chat (streaming), approval cards, a memory browser (search, edit, forget, why), tasks and reminders, and an action ledger.
- Authentication with a keychain token and CSRF protection for approvals. `sandy serve` runs under launchd.

**Exit:** the owner uses the web UI for one week without falling back to the CLI for core tasks.

### M5 — Proactive daily loop (≈ 12 d, ~3 weeks)
**Goal:** Sandy starts useful interactions itself, within limits.

- A morning brief covering calendar, due tasks, reminders, and "things you asked me to remember for today".
- An evening wrap-up (optional).
- Follow-ups: "You said you'd call Ali this week. Should I set a reminder?"
- Notifications with quiet hours and a daily budget. A preference learner that consumes confirmed candidates into interaction preferences (MEM-04).

**Exit:**
- The brief runs every day for 14 days.
- At least 70% of proactive prompts are accepted or found useful, based on the owner's rating.

### M6 — Hardening & v1.0 release (≈ 10 d, ~2 weeks)
- SQLCipher encryption, encrypted backups, file modes and an HMAC audit chain (SEC-05, SEC-07).
- Restore with WAL handling and a checksum check, a single-instance lock, and `sandy doctor` (OPS-02, OPS-03).
- God-file splits that remain (ARC-03) and test reorganisation (TST-03, TST-04).
- Docs covering the user guide, operations and ADRs. A `pipx`-installable release and a changelog.
- **v1.0 gate** (07) must pass, including the 4-week north-star usage target.

---

## 3. Legacy-plan mapping (for continuity)

| Legacy phase (master roadmap) | Covered by | Status after v1.0 |
|---|---|---|
| 1 Sandy Core | M0, M1, M3 | Achieved, with web search, files and tasks; background work covers reminders and jobs |
| 2 Identity & Continuity | M0, M6 (single device) | Single-device continuity achieved. Cross-device is post-v1 (08, H1) |
| 3 Memory & Personal Knowledge | M2 | Achieved |
| 4 Context & Perception | M2, M5 (digital context: calendar, time, tasks) | Partial. Physical and sensor perception is post-v1 |
| 5 Interaction & Communication | M1, M4 | Partial (text only; personality applied) |
| 6 Agency & Action | M3 | Achieved for local and personal tools |
| 7 Reasoning, Decision & Planning | M1 (EvidenceCollector), M3 (`plan.*`, `decide` tools) | Foundational |
| 8–12 | — | Post-v1 horizons (section 5 and doc 08) |

Legacy Phase 1 and Phase 2 reports are **history**. They do not count toward v1.0 gates.

---

## 4. Working agreements (how we build from now on)

1. **One vertical slice at a time.** A feature is started only when its consumer, interface and eval are defined.
2. **No new heuristic for language understanding.** Language understanding goes through a typed LLM call with a deterministic fallback, and each such call is tested on an eval set.
3. **Issue-driven.** Every change references an ID from 03 or a new ID added there. When a legacy gap is addressed, update 03.
4. **Definition of done per PR:**
   - tests and eval are updated;
   - the docs in `sandy-docs/` are updated if a contract changed;
   - there is a changelog entry;
   - CI is green.
5. **Naming by domain**, never by stage.
6. **Monthly review.** Update 01 (the status report) with metrics, and re-plan the remaining milestones.

---

## 5. After v1.0: horizons

| Horizon | Theme | Headline goals |
|---|---|---|
| **H1 — v1.x** (≈ 3–6 months after v1.0) | Everywhere & connected | An always-on home node, mobile/desktop clients over an authenticated tunnel, and email read and draft (send is approval-gated). Also Google/Apple calendar write, contacts, and voice in and out. |
| **H2 — v2** | Deeper intelligence | Research agent (multi-source, cited), planning assistant (goal → plan → weekly review), decision journal with outcome tracking and calibration, and a proper knowledge graph UI. |
| **H3 — v3** | Life domains | Personal finance (read-only aggregation, budgets, forecasting), health and routines (opt-in), relationship reminders, and a life archive. |
| **H4 — v4+** | Evolving entity | Self-evaluation dashboards, experiments over prompts and tools with automatic evals, specialist sub-agents with scoped toolsets, and optional personal fine-tunes and adapters. |

The detailed opportunity list is in `08-FUTURE-OPPORTUNITIES.md`.

---

## 6. Risks & mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Local models too weak for tool calling and structured output | Medium | High | Evaluate 3 models in M1 (e.g. Qwen2.5-7B-Instruct, Llama-3.1-8B, Gemma-2-9B). Allow a cloud model for `normal`-sensitivity tasks. Keep schemas small. |
| Scope creep from the 6,255-capability map | High | High | Hold to the non-goals above. Any addition needs an ADR and a milestone slot. |
| Refactor breaks the working foundation | Medium | High | The v2 pipeline sits behind a flag. The legacy suite stays green until deletion. Migrations are tested on a DB copy. |
| Memory quality erodes trust (wrong or duplicate memories) | Medium | High | Receipts and undo, confirm on low confidence, dedupe, `/why`, and a weekly "memory review" digest. |
| Security regression when real tools arrive | Medium | Critical | Approval tokens, sandbox, red-team eval in CI, and critical-tier tools disabled by default. |
| Solo-developer bandwidth | High | Medium | Milestones are independently shippable. M4 and M5 can be trimmed without blocking v1.0 metrics. |
| Provider API or cost changes | Medium | Low | The gateway abstraction, local-first defaults and a cost ledger. |
