# 01 — Project Status Report: Where Sandy Stands

**As of:** 2026-09-30 · **Commit:** `9628c5e` · **Verdict:** *Solid foundation, shallow intelligence, no real-world agency.*

---

## 1. Executive summary

Sandy was built in four days (2026-09-14 → 2026-09-17, 35 commits, ~71k lines inserted including docs)
across two self-declared phases:

- **"Phase 1 — Foundation & Persistent Identity":** 14 architecture layers implemented one by one
  (kernel, identity, memory, knowledge, context/world, reasoning, goals/values, planning, personality,
  agency, agents/learning, perception/interface, security, persistence).
- **"Phase 2 — Intelligence & Context":** real model providers (Gemini, Ollama), an intelligence
  orchestrator, context assembly, memory/knowledge grounding, response validation, controlled agency,
  and a red-team hardening pass.

Prior docs declare Phase 2 "HARDENED — PASS WITH DOCUMENTED LIMITATIONS". Our independent review
agrees that the **scaffolding is real and unusually disciplined** (provenance on every record,
default-deny security, hash-chained audit log, approval digests, idempotent actions, backup/restore
with validation). It **disagrees** that Sandy is intelligent or useful in daily life today:

| Dimension | Claimed | Actual |
|---|---|---|
| Conversation with a real LLM | Done | **Works** (Gemini SDK / Ollama HTTP), synchronous, no streaming |
| Understanding user intent | Done ("conversation intelligence") | **Heuristic** — substring keywords; "Is Pluto a planet?" → `planning` |
| Reasoning | Done (6 modes) | **Heuristic** — templated answers, constant confidences; only `answer` mode is used in production |
| Memory recall | Done (grounding) | **Lexical only** — full-table scan, no embeddings, no FTS, no decay |
| Learning | Done | **Audit log + approval state machine**; nothing is learned automatically; "remember that…" is misfiled as a formatting preference |
| Personality | Done | **Stored but never used** — dropped before the prompt and again inside provider adapters |
| Planning / prediction | Done | **CRUD only** — plans are empty skeletons, predictions are never generated |
| Acting in the world | "Controlled agency" | **None** — only `test.echo`, `test.fail`, `test.timeout` executors exist |
| Security | Done | **Real default-deny grant engine**, but no authentication; the AI principal can approve its own actions |
| Interfaces | CLI | **CLI REPL only**; 5 interface packages (api, web, desktop, mobile, voice) are empty |

**Bottom line:** Sandy today is a *well-tested personal-data kernel with an LLM chat on top*. Turning
it into the product described in the vision requires (a) fixing five critical defects, (b) pivoting the
intelligence layer from keywords to LLM-native understanding, and (c) building real tools.

---

## 2. Hard numbers

| Metric | Value | Note |
|---|---|---|
| Python source files (`src/`) | 122 | 61 of them are empty or ≤3-line re-export `__init__.py` |
| Source lines (`src/` + `tools/`) | ~24,850 | 5 files > 1,500 lines (agency 2,466 · reasoning 2,205 · planning 1,667 · learning 1,575 · security 1,531) |
| SQLite tables | 57 (+ `system_state`) | Each store creates its own DDL at startup |
| Test files / test functions | 87 / 709 | 747 collected with parametrization |
| Test result (`PYTHONPATH=src pytest`) | **743 passed, 4 skipped** in ~68 s | 4 skips = live Gemini/Ollama tests |
| Test result (plain `pytest`) | **Collection error — 0 run** | one test imports `sandy.*` instead of `src.sandy.*` |
| `import logging` occurrences in `src/` | 0 | No structured logging anywhere |
| `async def` occurrences in `src/` | 0 | Fully synchronous |
| Packaging (`pyproject.toml` / `setup.py`) | None | Only `requirements-models.txt` (1 line) |
| Root `README.md` | 0 bytes | Run command lives in a stray file named `Untitled` |
| Existing docs | ~2.4 MB, 80+ files | Includes a 590 KB features list and a 1.29 MB HTML map |

---

## 3. Maturity by subsystem

Scale: **0** absent · **1** stub/placeholder · **2** heuristic/partial · **3** functional & tested · **4** production-grade.

| Subsystem | Location | Maturity | One-line reality |
|---|---|---|---|
| Kernel / composition root | `core/kernel/kernel.py` | 3 | Hand-wires 21 services; double initialization; boot-time side effects |
| Configuration | `core/configuration/config.py` | 2 | 7 env vars; no range validation; no `.env` loading; `data_dir` not overridable |
| Identity | `core/identity/identity.py` | 3 | Persistent, but hardcoded id `sandy-primary`; non-atomic writes |
| Persistence / migrations / backup | `infrastructure/persistence/` | 3 | Real backup+validate+restore; new connection per query, never closed; domain tables outside migration system |
| Security / authorization / audit | `security/authorization/security.py` | 3 | Real default-deny; hash-chained audit; **no authentication**; AI can self-approve |
| Model providers | `providers/models/` | 3 | Clean abstraction + error taxonomy; no streaming, no tools, no token budget, no backoff |
| Orchestrator / pipeline | `cognition/orchestration/` | 2 | Correct flow; prompt truncation bug; stale state; personality dropped |
| Response validation | `cognition/orchestration/response_validation.py` | 2 | Regex rewrites of whole replies; false positives on normal answers; test literal `"project phoenix"` in prod |
| Conversation intelligence | `cognition/context/conversation_intelligence.py` | 2 | Substring intent/reference detection that misfires on most messages |
| Context & world model | `cognition/context/context.py`, `world.py` | 3 | Rich snapshot (~55 fields) — ~60% never reaches the model; 20+ queries per turn |
| Memory | `cognition/memory/memory.py` | 2 | Lexical scorer over full scan; no dedupe, decay, importance, embeddings |
| Knowledge | `cognition/knowledge/knowledge.py` | 2 | Bare CRUD; no search, provenance or confidence |
| Reasoning | `cognition/reasoning/reasoning.py` | 2 | 745-line `_answer` method of keyword branches; misroutes "can you…" |
| Planning / decisions / predictions | `cognition/planning/planning.py` | 2 | Solid DAG + weighted decisions; no generation; one real bug |
| Learning | `cognition/learning/learning.py` | 2 | Good approval lifecycle; heuristics misfile inputs; bypasses stores with raw SQL |
| Goals / values / motivation | `self/goals/goals.py` | 3 | Solid CRUD + structural conflicts; `relevant_goals` ≈ "all goals" |
| Personality / presence / relationship | `self/personality/personality.py` | 3 (storage) / 0 (effect) | Well-modeled, zero influence on responses |
| Agency (actions) | `agency/actions/agency.py` | 3 (control plane) / 0 (effect) | Excellent state machine; no real executors |
| Agents | `agency/agents/agents.py` | 1–2 | Single-shot capability call; escalation check after execution |
| Perception | `perception/text/perception.py` | 2 | Logs text I/O with correlation ids; no classification; voice/vision/sensors empty |
| Interfaces | `interfaces/cli/` | 2 | CLI REPL; domain logic misplaced in `cli/interaction.py`; sessions never ended |
| Observability | — | 0 | No logging; model call recorder exists but not wired |
| Scheduling / background work | `infrastructure/scheduling` | 0 | Empty package |
| Distributed / multi-device | `infrastructure/distributed` | 0 | Empty package (correctly deferred) |

---

## 4. What genuinely works today (keep and build on)

1. **Durable, provenance-aware data model.** Every memory, goal, entity and action carries `source`,
   timestamps and status; supersession of corrected memories preserves history.
2. **Default-deny authorization** with exact capability grants, secret-read denial, and a
   **SHA-256 hash-chained audit log** with a verifier.
3. **Action control plane**: intent → action → approval → execution → outcome, with legal-transition
   enforcement, **parameter-digest-bound approvals** (stale approvals rejected), idempotency keys,
   dry-run previews, timeout → `unknown` (never blindly retried), bounded retries, double security gate.
4. **Backup / validate / restore** using SQLite's online backup API, manifests with SHA-256 checksums,
   restore-to-alternate by default.
5. **Model provider abstraction** with Mock/Failing doubles, normalized error taxonomy, secret
   sanitization, and injectable transports for testing.
6. **Untrusted-data framing** in prompts — memories, knowledge and history are wrapped and labeled as
   evidence that cannot grant authority (needs escaping to be effective; see `SEC-06`).
7. **A large regression suite** (743 passing) including multi-process restart and multi-day continuity tests.

These are the parts a v1.0 should *inherit*, not rewrite.

---

## 5. What is broken or misleading (top 12)

Full register with fixes in `03-ISSUES-AND-FIXES.md`.

| ID | Sev | Problem |
|---|---|---|
| ARC-01 | P0 | Code imports `src.sandy.*`; the documented run command loads **two copies** of every module (`isinstance`/`except` break across them). No `pyproject.toml`. |
| TST-01 | P0 | The test suite **writes to the developer's real `data/sandy.db`** (`tests/end_to_end/test_regression.py:193`). |
| SEC-01 | P0 | `sandy-primary` (the AI) holds `approve action`; approvals are free-text `approved_by` strings; unknown approvers resolve to `user-primary`. |
| AGY-01 | P0 | Agent escalation guards run **after** the capability already executed (`agency/agents/agents.py:767` vs `:777`). |
| INT-01 | P0 | Prompt is built then clipped from the end — newest history, closing tags and the security note are dropped first (`model_context.py:531`). |
| INT-02 | P1 | Reference/intent detection uses substrings: "it" matches "with", "capital", "item" → nearly every message becomes an ambiguous follow-up and injects "Which item are you referring to?" into the next prompt. |
| INT-03 | P1 | Reasoning routes every "can you…" question to a capability refusal and injects it into the prompt. |
| INT-04 | P1 | Response validator replaces whole correct answers ("Reading files in Python is easy" → "I cannot access your bank account…"). |
| INT-05 | P1 | Personality/preferences never reach the model. |
| MEM-01 | P1 | Memory/knowledge retrieval is O(N) lexical scan, twice per turn; paraphrases never match. |
| TST-02 | P1 | Plain `pytest` fails at collection (one wrong import). |
| DOC-01 | P1 | Two contradictory definitions of Phase 1/2; all exit checklists unchecked while reports say PASS. |

---

## 6. Where we are on the roadmap

The original 12-phase roadmap (6,255 capabilities, 43 categories) and the executed phases **do not
line up** — the team re-scoped Phase 1 and Phase 2 during execution. Mapping what was built onto the
original roadmap:

| Original phase | Intended | Delivered | % (judgement) |
|---|---|---|---|
| 1 Sandy Core | Talk, reason, tools, web search, files, tasks, background jobs, notifications | Talk + heuristic reasoning; no tools/search/files/jobs/notifications | ~25% |
| 2 Identity & Continuity | Persistent identity across sessions/devices/versions | Single-device identity + session continuity + restart recovery | ~45% |
| 3 Memory & Knowledge | Memory intelligence, retrieval at the right time | Explicit lexical memory + corrections | ~20% |
| 4 Context & Perception | Situational model from digital/physical signals | Manually set situation + world entities; text only | ~15% |
| 5 Interaction | Natural communication, adaptive presence | CLI chat; personality unused | ~15% |
| 6 Agency | Meaningful workflows within autonomy limits | Control plane only, zero real actions | ~20% |
| 7–12 | Decision, research, life, finance, self-improvement, autonomy | Data models for goals/plans/decisions only | ~0–5% |

**Our position, in one sentence:** Sandy has built the *skeleton and immune system* of all 14 parts,
but none of the *muscles* (real understanding, real memory intelligence, real actions).

This review replaces the conflicting phase numbering with a **milestone plan (M0–M6 → v1.0)** defined
in `06-ROADMAP-AND-GOALS.md`, with measurable completion criteria in `07-DEFINITION-OF-DONE.md`.

---

## 7. Immediate recommendations (next 3 weeks)

1. **Stop feature work.** Execute milestone **M0 — Stabilize** (all P0 items + packaging + test isolation).
2. **Adopt `sandy-docs/` as the source of truth**; archive `docs/`.
3. **Decide the intelligence pivot** (LLM-native understanding with structured output; ADR-003 in HLD).
4. **Choose one daily-use scenario** as the north star for v1.0 (recommended: *"morning brief +
   remember-and-recall + safe local actions"*) and measure every milestone against it.
5. **Rotate the Gemini key if it was ever shared**; confirm `.env` has never been committed (it is
   currently git-ignored and untracked — good).

---

## 8. Note on this review's own footprint

While verifying the test suite, running `pytest` executed `tests/end_to_end/test_regression.py::test_python_module_entry_point`,
which boots the real kernel against `data/sandy.db` (issue `TST-01`). That run added a startup runtime
record and audit/infra events to the developer database; no user content was read or altered. This is
exactly the defect `TST-01` describes, and it will happen to anyone running the suite until it is fixed.
