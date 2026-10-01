# 03 — What Went Wrong, and How to Fix It

This is the **single consolidated issue register** for Sandy. It supersedes the three legacy gap
registers (`G01–G20`, `FS01–FS17/RW01–07`, `RW-A…J/RW-L1…6`). Each entry has the evidence, why it
matters, the fix, and an effort estimate in engineer-days (d).

**Severity:** P0 = fix before any feature work · P1 = fix in the next milestone · P2 = planned refactor · P3 = hygiene.

---

## 0. Root causes (the "why" behind most issues)

Before listing defects, these are the **process mistakes** that produced them. Fixing symptoms without
changing these will reproduce the same class of bug.

| # | Root cause | Symptom in the code | Correction |
|---|---|---|---|
| RC-1 | **Breadth before depth.** All 14 architecture parts were built to "minimal" level in 4 days. | 40 empty packages; features computed but never consumed; no real actions. | Build **vertical slices** end-to-end for one real use case at a time (see 06). |
| RC-2 | **Hand-coded language understanding.** Keyword/regex logic was written for tasks an LLM does better. | ~5,000 lines of brittle heuristics that misfire on ordinary sentences. | LLM with structured output for understanding; deterministic code for policy, storage, and verification only. |
| RC-3 | **Tests fitted to fixtures, not behavior.** Red-team prompts were patched with literals. | `"project phoenix"` in production; source-grep tests; `assert True`. | Evaluation datasets with held-out cases; behavior tests; no fixture strings in `src/`. |
| RC-4 | **Stage-numbered artifacts.** Work organized by build stage (2A, 2E, S9). | Test files, comments, docs named by stage; duplicated closure docs. | Organize by domain/behavior. Stages live only in git history and the changelog. |
| RC-5 | **"Complete" declared by report, not by gate.** | PASS claims beside 0/96 checked boxes; one wrong import breaks plain `pytest`. | CI with objective gates (tests, lint, type-check, eval scores) decides "done". |
| RC-6 | **No packaging / tooling baseline.** | `src.sandy` imports, dual module trees, no lint, no type-check, no logging. | Stage-0 engineering baseline done properly (M0). |

---

## 1. Architecture & packaging (`ARC`)

### ARC-01 · P0 · Package imports itself as `src.sandy` — two module trees load
- **Evidence:** 36 source files and 87 test files use `from src.sandy…`. The run command in `Untitled` uses `PYTHONPATH=src -m sandy.interfaces.cli`, which loads `sandy.*` *and* `src.sandy.*`; `InterfaceError` exists twice. No `pyproject.toml`.
- **Impact:** `isinstance`/`except` silently fail across the boundary; module-level state duplicated; impossible to install or distribute.
- **Fix:**
  1. Add `pyproject.toml` (hatchling or setuptools), `packages = ["src/sandy"]`, `[project.scripts] sandy = "sandy.interfaces.cli.cli:main"`.
  2. Codemod: `sed -i '' 's/\bsrc\.sandy\b/sandy/g'` across `src/ tests/ tools/`; prefer relative imports inside the package.
  3. `pip install -e ".[dev]"`; set `pytest.ini` → `pythonpath = src` (or rely on the editable install).
  4. Delete the shims `src/sandy/kernel.py`, `src/sandy/cli.py` and the file `Untitled`.
- **Effort:** 1 d.

### ARC-02 · P1 · Dependencies undeclared
- **Evidence:** only `google-genai` in `requirements-models.txt`; pytest, pydantic etc. installed ad hoc.
- **Fix:** declare runtime deps and extras (`[dev]`: pytest, ruff, mypy, import-linter; `[gemini]`, `[ollama]`); lock with `uv lock` or `pip-tools`.
- **Effort:** 0.5 d.

### ARC-03 · P2 · God files
- **Evidence:** `agency.py` 2,466 · `reasoning.py` 2,205 (one method 745 lines) · `planning.py` 1,667 · `learning.py` 1,575 · `security.py` 1,531 · `persistence.py` 1,273.
- **Fix:** split along the already-reserved packages: `agency/{capabilities,actions,approvals,outcomes,executors}`, `security/{authentication,authorization,audit}`, `infrastructure/persistence/{state,migrations,backup,runtime}`, `planning/{plans,decisions,predictions}`. One store per file. Target < 600 lines per module.
- **Effort:** 5–8 d (mechanical, test-protected).

### ARC-04 · P2 · 40 empty / shim packages over-promise the architecture
- **Evidence:** all of `shared/`, `interfaces/{api,web,desktop,mobile,voice}`, `infrastructure/{distributed,…}`, `perception/{voice,vision,sensors,events}`, `security/{audit,…}`, shims in `self/*`, `agency/*`, `cognition/{decision,prediction}`.
- **Fix:** delete every empty package now; recreate a package the day it gets code. Keep the target tree in the HLD, not in the filesystem.
- **Effort:** 0.5 d.

### ARC-05 · P2 · Inverted layering and hidden cycles
- **Evidence:** `core.kernel` imports `interfaces.cli.interaction`; `interfaces` imports `cognition`; context imports orchestration; back-patching `conversation.intelligence = …` (`kernel.py:366`).
- **Fix:** enforce layer contracts with `import-linter` (`shared ← infrastructure ← domain ← application ← interfaces`); move `interaction.py` to `application/interaction.py`; break cycles with protocols in `shared/protocols` and constructor injection; add `__all__` to every module and drop `import *`.
- **Effort:** 3 d.

### ARC-06 · P2 · Kernel wiring bugs
- **Evidence:** `kernel.py:339` `max_goals=config.max_context_plans`; `:341-342` hardcoded `max_memories=5`, `max_knowledge_items=5`.
- **Fix:** add `max_context_goals`; use the config fields.
- **Effort:** 0.25 d.

### ARC-07 · P3 · Double initialization at boot
- **Evidence:** every store initialized in `create_kernel` and again in `start()`; `PRAGMA integrity_check` runs twice.
- **Fix:** initialize once in `start()`; run `quick_check` at boot and full check on demand.
- **Effort:** 0.5 d.

### ARC-08 · P3 · Duplicated utilities
- **Evidence:** `_now()` in 5+ files; `_tokens` in 4 places; three confidence clamps; three forbidden-key filters; duplicated memory DDL (persistence.py:561 vs memory.py:188).
- **Fix:** `sandy/shared/{time.py,text.py,validation.py,redaction.py}`.
- **Effort:** 1 d.

---

## 2. Security (`SEC`)

### SEC-01 · P0 · The AI can approve its own actions; approval is a free-text string
- **Evidence:** `security.py:422-428` grants `sandy-primary` all user grants including `("approve","action")`; `kernel.py:261` `allow_privileged_authority=True`; `normalize_action_authority` maps unknown strings to `USER_PRINCIPAL_ID` (`security.py:1480-1484`). Probe: `approved_by="totally-unknown-principal"` approved a high-risk action.
- **Impact:** human-in-the-loop — the core safety promise — is not enforced.
- **Fix:**
  1. Remove `approve action` from `sandy-primary` and `system-primary`.
  2. Unknown principals → **reject**, never default to user.
  3. Introduce `ApprovalToken(action_id, parameters_digest, principal_id, nonce, issued_at, expires_at, hmac)` issued **only by the interface layer** after an explicit user confirmation; `approve_action` requires a valid token; approver ≠ requester.
  4. Default `allow_privileged_authority=False`.
- **Effort:** 2 d. **Tests:** unknown approver rejected; sandy cannot approve; token replay/expiry/digest-mismatch rejected.

### SEC-02 · P1 · No authentication; identities are strings
- **Fix:** kernel creates a `PrincipalContext` object for the local user at session start (OS-user bound for local CLI; token/passkey for API later). Services accept `PrincipalContext`, not `str`. Persistence export **fails closed** when no security service; never default actor to `system-primary` (`persistence.py:1268-1270`).
- **Effort:** 2 d.

### SEC-03 · P1 · Revoked default grants resurrect on every boot
- **Evidence:** `_ensure_default_grants` runs on each `initialize()` (twice per boot) and re-inserts deleted grants (`security.py:393-445`).
- **Fix:** seed once via a migration; store revocations as `allowed=0` tombstones.
- **Effort:** 0.5 d.

### SEC-04 · P1 · User-facing paths bypass authorization
- **Evidence:** CLI `/remember`, `/memories` (`cli.py:41-70`) and `InteractionService.handle_text` never call `authorize`.
- **Fix:** all reads/writes go through application services that take `PrincipalContext` and call `authorize`. CLI becomes a thin adapter.
- **Effort:** 1 d.

### SEC-05 · P2 · Audit chain racy and forgeable
- **Evidence:** previous hash read outside transaction (`security.py:1250-1315`); ordering by `created_at` + random `event_id`; unkeyed SHA-256.
- **Fix:** `seq INTEGER PRIMARY KEY AUTOINCREMENT`; read-prev + insert under `BEGIN IMMEDIATE`; HMAC-SHA256 with a key stored in the OS keychain (macOS Keychain via `keyring`).
- **Effort:** 1 d.

### SEC-06 · P1 · Prompt-injection by tag breakout
- **Evidence:** memory/knowledge/history inserted raw inside `<UNTRUSTED_…>` tags (`model_context.py:152-154, 471, 493`); only two leading phrases stripped.
- **Fix:** escape `& < > "` in all untrusted content and attributes; use per-request random delimiters (`<<UNTRUSTED:9f3a…>>`); send history as native chat roles; keep the security contract in the first (never-clipped) system block.
- **Effort:** 1 d.

### SEC-07 · P2 · Personal data unencrypted at rest; permissive file modes
- **Evidence:** `data/sandy.db` mode 644; backups plaintext.
- **Fix:** `chmod 700 data/`, `600` files on creation; SQLCipher (via `sqlcipher3`) with key in OS keychain; encrypt backup archives (age/Fernet).
- **Effort:** 2 d.

### SEC-08 · P2 · Weak redaction
- **Fix:** add patterns for `AIza[0-9A-Za-z_-]{35}`, JWTs, `sk-ant-…`, generic `KEY VALUE`; additionally redact exact values of known env secrets. Remove test literals from `sanitization.py:63-68`.
- **Effort:** 0.5 d.

### SEC-09 · P3 · Mislabelled audit events, dead checks
- **Evidence:** trust change logged as `permission_granted` (`security.py:775`), revoke as `permission_denied` (`:870`); unreachable self-grant checks (`:811-828`).
- **Fix:** dedicated event types; remove dead branches.
- **Effort:** 0.5 d.

---

## 3. Intelligence pipeline (`INT`)

### INT-01 · P0 · Prompt clipped from the end — newest context and security note lost
- **Evidence:** `model_context.py:531-532` joins all sections then `_clip(system_text, 8000)`; history (oldest→newest) and security note come last.
- **Fix:** section-level token budgets built by a `PromptBudgeter`: fixed blocks (identity + security contract) first and never clipped; history trimmed **from the oldest end**; evidence ranked and truncated per item; budgets in tokens via provider tokenizer (fallback 4 chars/token) sized from the model's context window.
- **Effort:** 1.5 d. **Test:** 50-turn conversation still contains latest turn and security note.

### INT-02 · P1 · Conversation intelligence misfires on most messages
- **Evidence:** `conversation_intelligence.py:121-137, 346, 371, 390`: substring markers (`"it"` in "with"), `startswith("no")`, `"plan"` in "planet"; results in persistent "Which item are you referring to?".
- **Fix (short term, 0.5 d):** word-boundary regex, exclude the current message from candidates, never persist `pending_clarification` from heuristics.
- **Fix (target, M1):** replace with one LLM call returning a typed `TurnAnalysis` (intent, topic, references, correction, memory-worthy facts) — see LLD §4.

### INT-03 · P1 · Reasoning converts every "can you…" into a capability refusal
- **Evidence:** `_CAPABILITY_QUESTION_RE` includes bare `can you` (`reasoning.py:21-27`), checked second (`:800`).
- **Fix (short term):** remove `can you`; word-boundary all focus keywords. **Target:** reasoning engine becomes an *evidence collector* and never emits conclusions for general questions (ADR-003).
- **Effort:** 0.25 d short term.

### INT-04 · P1 · Validator rewrites legitimate answers
- **Evidence:** each rule replaces the entire response (`response_validation.py:337-470`). Examples: "Reading files in Python is easy" → bank/files refusal; "Before executing the migration…" → "I have not executed any action".
- **Fix:** restrict to **first-person, past-tense claims** about Sandy's own actions/approvals/identity; compare against the *actual* action ledger (`recent_action_outcomes`, `awaiting_approval_actions`) instead of hardcoded `False` (`orchestrator.py:466-467`); redact the offending sentence and append a factual note rather than replacing the reply; delete the `"project phoenix"` literal (`:617`). Long term: structured output makes claims explicit fields.
- **Effort:** 2 d.

### INT-05 · P1 · Personality and preferences never reach the model
- **Evidence:** `build_model_messages` ignores them; `gemini.py:162`, `ollama.py:113` discard `interaction_context`.
- **Fix:** a bounded "Style" block in the system prompt built from `InteractionContext` (verbosity, formality, format preference, directness) + presence mode.
- **Effort:** 0.5 d.

### INT-06 · P2 · Model sees the previous turn's conversational state
- **Evidence:** assembler reads persisted state (`assembly.py:227`) while current state is saved after the model call (`conversation_service.py:163-207`).
- **Fix:** carry `candidate_state` in `IntelligenceRequest`.
- **Effort:** 0.25 d.

### INT-07 · P1 · False contradictions short-circuit answers
- **Evidence:** `_PROJECT_CLAIM_RE` (`reasoning.py:13-16`) over-captures; contradictions short-circuit most focuses (`:857-881`).
- **Fix:** current project = structured world entity (single source of truth); contradiction checks limited to structured fields and to the question's focus.
- **Effort:** 0.5 d.

### INT-08 · P2 · Reasoning engine is 745 lines of templated branches with constant confidences
- **Fix:** see ADR-003 — reduce to `EvidenceCollector` (typed evidence with provenance and retrieval score) + `PolicyChecker` (missing info / contradictions on structured data). Delete templated answer generation. Keep `compare`/`decide` only as deterministic tools the LLM can call.
- **Effort:** 4 d (with M1).

### INT-09 · P1 · No streaming, no tool calling, no async
- **Fix:** extend `ModelInterface` with `stream()` and `generate(tools=…, response_schema=…)`; Gemini function-calling + JSON schema, Ollama `tools` + `format: json`; async via `httpx.AsyncClient`. See LLD §3.
- **Effort:** 4 d.

### INT-10 · P2 · Provider robustness
- **Evidence:** substring error classification (`gemini.py:127-135`); new client per call (`:74`); no backoff (`base.py:89`); timeouts retried; Ollama `num_ctx` unset, 4xx retried.
- **Fix:** classify via `google.genai.errors.APIError.code`; cache client; exponential backoff with jitter; don't retry timeouts or 4xx; set `num_ctx` from config; map finish reasons (SAFETY, MAX_TOKENS).
- **Effort:** 1.5 d.

### INT-11 · P2 · Orphan user turns and lost error types
- **Evidence:** user message persisted before model call, never marked failed (`conversation_service.py:147`); `_raise_intelligence_failure` collapses error types (`:266-273`).
- **Fix:** `conversation_messages.status` (`pending|complete|failed`); history excludes failed turns; propagate `result.error_type`.
- **Effort:** 0.5 d.

### INT-12 · P3 · Silent `except Exception: pass`
- **Evidence:** `orchestrator.py:448, 573, 588, 620`; `conversation_service.py:169, 206, 263`.
- **Fix:** log with correlation id at WARNING; count in metrics.
- **Effort:** 0.25 d.

---

## 4. Memory, knowledge, learning (`MEM`)

### MEM-01 · P1 · Lexical-only, full-scan retrieval
- **Evidence:** `memory.py:479-493` loads all rows per query; grounding scans all knowledge; runs twice per turn.
- **Fix:** hybrid retrieval — SQLite **FTS5** (BM25, porter tokenizer) + **embeddings** (`sqlite-vec`; local model e.g. `nomic-embed-text` via Ollama or Gemini `text-embedding-004`), fused with Reciprocal Rank Fusion, then recency/importance re-rank. One `RetrievalService` for memory, knowledge and world entities. See LLD §5.
- **Effort:** 4 d.

### MEM-02 · P1 · No automatic memory formation
- **Evidence:** ordinary chat never writes durable memory (legacy FS04); "remember that…" misfiled as formatting preference (`learning.py:1536-1539`).
- **Fix:** LLM `TurnAnalysis.memory_candidates` → `MemoryCandidate` (type, content, confidence, sensitivity) → policy: auto-save low-sensitivity facts the user stated explicitly; ask confirmation for inferred or sensitive ones; show "Saved to memory" receipts; `/forget` undo.
- **Effort:** 3 d.

### MEM-03 · P2 · Learning bypasses stores with raw SQL
- **Evidence:** `learning.py:1123-1177`; archive row gets `created_at=now`.
- **Fix:** `MemoryStore.supersede(id, new_content, tx)` and `KnowledgeStore.update(id, …, tx)` accepting a transaction; preserve original `created_at`.
- **Effort:** 0.5 d.

### MEM-04 · P2 · Learning heuristics misfile inputs; candidates never consumed
- **Evidence:** `"table"` matches "comfortable"; candidates start **active** despite docstring; `capability_metadata` raises; confirmed candidates unused.
- **Fix:** candidates come from `TurnAnalysis`; start `tentative`; a `PreferenceApplier` consumes confirmed candidates into `InteractionPreferences`; delete `capability_metadata` target until needed.
- **Effort:** 1 d.

### MEM-05 · P2 · No decay, dedupe, consolidation, or retention
- **Fix:** columns `importance`, `access_count`, `last_accessed_at`, `content_hash`; dedupe on hash + embedding similarity > 0.95; score with `exp(-Δt/τ)` recency; nightly consolidation job (merge near-duplicates, summarize episodic → semantic); retention for `reasoning_records` (30 d), `experiences` (90 d), perception events (30 d).
- **Effort:** 2 d.

### MEM-06 · P3 · Knowledge store hygiene
- **Fix:** `source`, `confidence`, `entity_id` columns; domain errors instead of raw `IntegrityError`; `rowcount` checks.
- **Effort:** 0.5 d.

### MEM-07 · P2 · Planning bug and N+1 queries
- **Evidence:** `planning.py:1477-1505` `deps` variable reuse; `ready_steps` N+1.
- **Fix:** rename loop var `step_deps`; load steps+deps with one join. Add regression test.
- **Effort:** 0.5 d.

### MEM-08 · P3 · Learning idempotency bug
- **Evidence:** `learning.py:943-957` checks only latest 50 signals.
- **Fix:** `self.signals.get(f"sig-{experience_id}")`.
- **Effort:** 0.1 d.

---

## 5. Agency (`AGY`)

### AGY-01 · P0 · Agent escalation guard runs after execution
- **Evidence:** `agents.py:767` executes; guards at `:777-791`. Probe: `become_system=True` + `test.echo` → outcome `executed=True`.
- **Fix:** validate `task.input` against a strict schema **before** any Agency call; reject unknown keys; early return. Test combining capability + escalation flag.
- **Effort:** 0.25 d.

### AGY-02 · P1 · Running a task auto-approves it
- **Evidence:** `agents.py:677-678`.
- **Fix:** require `status == "approved"`; add `AGENT_LEGAL_TRANSITIONS`.
- **Effort:** 0.25 d.

### AGY-03 · P1 · Actions can be stuck in `executing`
- **Evidence:** second security gate and executor lookup raise outside try (`agency.py:2265-2280`).
- **Fix:** everything after the `executing` transition in `try/finally` → `failed`/`unknown`; startup sweeper moves stale `executing` → `unknown`.
- **Effort:** 0.5 d.

### AGY-04 · P1 · Post-execution error causes duplicate side effects
- **Evidence:** `_serialize_result` inside same try as executor (`agency.py:2285`); probe: executor ran twice.
- **Fix:** separate executor exceptions from post-processing; post-execution errors → `unknown` (non-retryable).
- **Effort:** 0.25 d.

### AGY-05 · P1 · Capability risk/approval can be downgraded without authorization
- **Evidence:** `CapabilityStore.update_capability`, `set_requires_approval`, `set_enabled` (`agency.py:566+`).
- **Fix:** route through `authorize(…, "configure", "capability")`; audit; forbid lowering `risk_level` at runtime (only via signed capability manifest / migration).
- **Effort:** 0.5 d.

### AGY-06 · P1 · No real executors — Sandy cannot act
- **Fix:** M3 tool set with sandboxing (see HLD §7, LLD §7): `notes.*`, `reminders.*`, `files.read/search` (allow-listed dirs, read-only first), `web.search`, `web.fetch`, `calendar.read` (ICS/CalDAV), `shell.run` (disabled by default, critical risk).
- **Effort:** 8–12 d.

### AGY-07 · P2 · Retry mutates state before permission; reuses old approval
- **Fix:** check first; require fresh approval for high-risk retries.
- **Effort:** 0.25 d.

### AGY-08 · P3 · Hacks
- **Evidence:** `"[unmet]"` description prefix (`agency.py:1645`), monkeypatched method (`:1501`), unreachable branch (`:1810`), `assert` for control flow in 12 places, `allowed_operation_types` unenforced.
- **Fix:** typed requirement status; remove monkeypatch; raise explicit errors; enforce allow-list.
- **Effort:** 1 d.

---

## 6. Operations & persistence (`OPS`)

### OPS-01 · P1 · Connection per query, never closed
- **Evidence:** `state.py:57-111`; `with sqlite3.connect()` doesn't close.
- **Fix:** one long-lived connection per thread (`threading.local`) with PRAGMAs set once; `contextlib.closing` elsewhere; `check_same_thread=False` + lock if shared.
- **Effort:** 1 d. Expected: 5–10× fewer syscalls per turn.

### OPS-02 · P2 · Restore ignores WAL sidecars and checksum
- **Fix:** `PRAGMA wal_checkpoint(TRUNCATE)` before swap; move/remove `-wal`/`-shm`; verify manifest SHA-256; restore via `backup()` into live connection.
- **Effort:** 0.5 d.

### OPS-03 · P2 · Runtime ledger begins before boot completes; no instance lock
- **Fix:** `begin_runtime()` at end of `start()`; advisory lock file (`fcntl.flock`) on `data/sandy.lock`.
- **Effort:** 0.5 d.

### OPS-04 · P1 · No logging or observability
- **Evidence:** 0 `import logging` in `src/`; recorder unwired.
- **Fix:** `structlog`/stdlib JSON logging with `request_id`/`correlation_id` (unify the two ids — legacy G09); log file `data/logs/sandy.jsonl` rotated; metrics table (latency, tokens, cost, tool calls); `sandy doctor` command.
- **Effort:** 1.5 d.

### OPS-05 · P2 · Domain schema outside the migration system
- **Fix:** move every `CREATE TABLE` into numbered migrations (`migrations/003_domain_baseline.sql` …); stores stop creating DDL; integrity check derives table list from migrations.
- **Effort:** 2 d.

### OPS-06 · P2 · Config gaps
- **Fix:** `pydantic-settings` `SandyConfig` with validation and `.env` loading; `SANDY_DATA_DIR`, `SANDY_ENV`; default data dir `~/Library/Application Support/Sandy` (macOS) / XDG, not the repo.
- **Effort:** 1 d.

### OPS-07 · P3 · Sessions never ended; non-atomic multi-step writes
- **Fix:** end session on exit/atexit; wrap identity creation and session+conversation creation in `state.transaction()`.
- **Effort:** 0.5 d.

---

## 7. Tests (`TST`)

### TST-01 · P0 · Test suite writes to the real database
- **Evidence:** `tests/end_to_end/test_regression.py:193-206` runs `python -m src.sandy.kernel` with inherited env → default `data/sandy.db`. `test_production_db_not_used_as_fixture` is `assert True` (`tests/persistence/test_persistence.py:383`).
- **Fix:** pass `SANDY_DATA_DIR=<tmp>` and strip `MODEL_*`/`GEMINI_*` from subprocess env; add an autouse session fixture that fails the run if `<repo>/data` mtime/hash changes.
- **Effort:** 0.5 d (needs OPS-06 `SANDY_DATA_DIR`).

### TST-02 · P0 · Plain `pytest` fails at collection
- **Evidence:** `tests/unit/test_grounding_preference_query_expansion_stage4.py:3`.
- **Fix:** resolved by ARC-01.

### TST-03 · P2 · Stage-named test files
- **Fix:** reorganize by domain (`tests/unit/agency/test_state_machine.py`, …); move kernel-level tests out of `unit/`; merge overlapping closure files.
- **Effort:** 2 d.

### TST-04 · P2 · Source-grep, docstring and `not hasattr` tests
- **Fix:** replace isolation greps with `import-linter` contracts; delete docstring/`hasattr` assertions.
- **Effort:** 0.5 d.

### TST-05 · P1 · No quality evaluation
- **Fix:** `tests/evaluation/` with labeled datasets: intent/turn-analysis (200 cases), memory recall (100 query→memory pairs, measure recall@5 / MRR), response safety (false-claim and false-refusal rates), red-team injection set. Run with a pinned local model nightly; thresholds in CI.
- **Effort:** 3 d.

### TST-06 · P2 · Coverage gaps
- Missing: AGY-01/03/04/05/07, unknown approver, perception units, `classify_intent` boundaries, `relevant_goals` negatives, prompt budgeting.
- **Effort:** 1.5 d.

### TST-07 · P3 · Red-team script not a test
- **Fix:** convert `tools/repro_phase2_redteam.py` into `pytest -m live` with assertions; use `TemporaryDirectory`.
- **Effort:** 0.5 d.

### TST-08 · P1 · No CI, lint or type-check
- **Fix:** GitHub Actions: `ruff check`, `ruff format --check`, `mypy --strict` (gradually), `pytest -q`, `lint-imports`, coverage ≥ 80%.
- **Effort:** 1 d.

---

## 8. Product / behavior (`PER`)

### PER-01 · P2 · `relevant_goals` returns everything
- **Evidence:** `goals.py:1433-1435`.
- **Fix:** rank by focus/entity overlap and priority; "current" as tie-breaker.

### PER-02 · P3 · Values/motivations use goal statuses
- **Fix:** `VALUE_STATUSES = {active, archived}`.

### PER-03 · P2 · Presence never expires; personality not evolvable
- **Fix:** presence TTL / cleared at session end; personality changes via explicit user edits + learning candidates only.

### PER-04 · P1 · The product has no daily-use loop
- **Evidence:** only CLI chat + manual `/remember`. No reminders, briefings, notifications, tasks.
- **Fix:** v1.0 scope in 06 centers on three loops: *capture* (remember anything), *recall* (ask anything about my life), *act* (reminders, notes, safe local actions, morning brief).

---

## 9. Documentation (`DOC`)

| ID | Sev | Problem | Fix |
|---|---|---|---|
| DOC-01 | P1 | Contradictory phase definitions; unchecked checklists vs PASS claims | Adopt milestone plan in 06; mark legacy phases as history |
| DOC-02 | P1 | Three overlapping gap registers | This document is the only register; map legacy IDs (table below) |
| DOC-03 | P2 | 12 Cursor logs + 20 stage reports cite ~70 dead paths | Move `docs/` → `docs/archive/2026-09-legacy/` untouched |
| DOC-04 | P2 | No ADRs | ADR-001…010 in HLD §10; future ADRs in `sandy-docs/adr/` |
| DOC-05 | P1 | Empty README; run command in `Untitled` | Write README (install, configure, run, test) after ARC-01 |
| DOC-06 | P3 | `features.md` 590 KB unstructured, ~206 duplicate titles; HTML map duplicates it | Convert to `capabilities.yaml` (id, category, title, milestone, status); generate MD/HTML from it |
| DOC-07 | P3 | Typos/naming (`eixit-criteria…`), `.DS_Store` committed | Resolved by archiving; add `.DS_Store` to git hygiene |

**Legacy ID → new ID mapping (selected):**

| Legacy | New | Legacy | New |
|---|---|---|---|
| G07 / FS10 (ContextService fallback) | ARC-05 | G09 (correlation vs request id) | OPS-04 |
| G10 / FS12 / FS17 / RW-L3 (lexical only) | MEM-01 | G11 (no knowledge graph) | Roadmap M2 |
| G12 / FS13 (no tool loops) | AGY-06, INT-09 | G18 (crash mid-execution) | AGY-03 |
| FS04 (no auto memory) | MEM-02 | FS09 (flaky restore assert) | OPS-02 / TST-06 |
| RW-L2 / RW06 (heuristic validation) | INT-04 | RW-L6 (.env not loaded) | OPS-06 |
| RW05 (shallow contradictions) | INT-07 | G19 / FS14 (single-user) | Future (08) |

---

## 10. Fix sequencing

**Milestone M0 — Stabilize (≈ 15 engineer-days, ~3 calendar weeks).** Order matters:

1. ARC-01 packaging + imports → TST-02 resolved (1 d)
2. OPS-06 config (`SANDY_DATA_DIR`) → TST-01 test isolation (1.5 d)
3. TST-08 CI + ruff + import-linter baseline (1 d)
4. SEC-01, AGY-01, AGY-02, AGY-03, AGY-04, AGY-05 (4 d)
5. INT-01 prompt budgeter, INT-03, INT-05, INT-06, SEC-06 (3.5 d)
6. OPS-01 connections, OPS-04 logging (2.5 d)
7. ARC-04 delete empty packages, ARC-06 wiring (0.75 d)
8. DOC-03/05 archive legacy docs, README (0.5 d)

**Exit gate for M0:** plain `pytest` green; CI green; zero writes to `<repo>/data` during tests; every P0
closed with a regression test; `sandy` console script runs a chat against Ollama.

P1 items not in M0 are scheduled into M1–M3 in `06-ROADMAP-AND-GOALS.md`. P2/P3 are handled as
"boy-scout" work inside the milestone that touches the same module.
