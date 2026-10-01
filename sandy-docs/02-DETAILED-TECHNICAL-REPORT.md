# 02 — Detailed Technical Report

A subsystem-by-subsystem account of **how Sandy actually works at commit `9628c5e`**, what is real,
what is heuristic, and what is stubbed. Issue IDs refer to `03-ISSUES-AND-FIXES.md`.

---

## Contents

1. Repository layout
2. Runtime: boot, composition, request lifecycle
3. Core: configuration, identity, kernel
4. Infrastructure: state, persistence, migrations, backup
5. Security
6. Model providers
7. Orchestration: context assembly, prompt, validation
8. Conversation & conversation intelligence
9. Context & world model
10. Memory & knowledge
11. Reasoning
12. Planning, decisions, predictions
13. Learning
14. Self: goals, values, motivation, personality, presence, relationship
15. Agency & agents
16. Perception & interfaces
17. Tests
18. Documentation estate
19. Cross-cutting observations

---

## 1. Repository layout

```
project-sandy/
├── src/sandy/                # 122 .py files; code imports itself as `src.sandy.*`
│   ├── core/                 # kernel, configuration, identity (+ empty runtime, lifecycle)
│   ├── infrastructure/       # persistence (+ 6 empty: distributed, messaging, networking, observability, scheduling, storage)
│   ├── security/             # authorization (+ 5 empty: audit, authentication, identity, policies, trust)
│   ├── providers/models/     # mock, failing, gemini, ollama (+ empty embeddings, vector_stores, speech, vision, external)
│   ├── cognition/            # context(7), orchestration(7), memory, knowledge, reasoning, planning, learning
│   │                         #   decision/ and prediction/ are re-export shims of planning
│   ├── self/                 # goals, personality (+ values, motivation, presence, relationship = shims)
│   ├── agency/               # actions, agents (+ capabilities, approvals, outcomes = shims)
│   ├── perception/text/      # (+ empty voice, vision, sensors, events)
│   ├── interfaces/cli/       # (+ empty api, web, desktop, mobile, voice)
│   ├── shared/               # entirely empty (errors, events, models, protocols, utilities)
│   ├── kernel.py, cli.py     # compatibility shims
├── tests/                    # 87 test files: unit(60) integration(14) e2e(4) persistence(7) security(2); evaluation/, performance/ empty
├── tools/repro_phase2_redteam.py   # manual Ollama red-team script (no assertions)
├── docs/                     # ~2.4 MB legacy docs
├── data/sandy.db             # live personal database (git-ignored)
├── .env / example.env        # env for model provider (git-ignored / tracked template)
├── pytest.ini                # pythonpath = .   (wrong for src layout)
├── requirements-models.txt   # google-genai>=1.0.0 (only dependency declared)
├── Untitled                  # the actual run command
└── README.md                 # empty
```

**Observation:** the directory tree was designed for the *target* architecture (~40 reserved
packages), while the code lives in ~20 large modules. The tree over-promises (`ARC-04`).

---

## 2. Runtime

### 2.1 Boot sequence (`core/kernel/kernel.py:168-391`, `create_kernel`)

1. `SandyState(data_dir/"sandy.db").initialize()` → creates `system_state`.
2. `PersistenceService.initialize()` → `schema_migrations`, migrations 001 (infrastructure) and 002 (memory correction columns), local node row.
3. `load_or_create_identity(state)` → four `system_state` keys; id is always `sandy-primary`.
4. `SecurityService.initialize()` → default-deny policy, 3 principals (`user-primary`, `sandy-primary`, `system-primary`), bootstrap grants. Injected into persistence by setter.
5. `persistence.begin_runtime()` → marks any previous `active` runtime `interrupted`, inserts a new runtime row. **Runs before domain stores exist** (`OPS-03`).
6. Construct + initialize ~20 domain services (memory, knowledge, conversation, personality, model provider, goals, reasoning, planning, agency, agents, learning, perception, interface, interaction, world, context, grounding, assembler, action intelligence, orchestrator).
7. Back-patch cycles: `conversation.intelligence = orchestrator`, `conversation.learning = learning` (`kernel.py:366-367`).

`SandyKernel.start()` then **re-initializes every store** and runs the full `PRAGMA integrity_check`
a second time (`ARC-07`). `main()` boots and exits — it is a smoke test, not a daemon.

### 2.2 Entry points

- Documented (file `Untitled`): `PYTHONPATH=src .venv/bin/python -m sandy.interfaces.cli`
- Docstrings: `python -m src.sandy.cli` / `python -m src.sandy.kernel`

Because all internal imports are `src.sandy.*` while the entry module is `sandy.*`, Python loads the
package **twice**. Confirmed: `sandy.interfaces.cli.interaction is src.sandy.interfaces.cli.interaction` → `False` (`ARC-01`).

### 2.3 Request lifecycle (one chat turn)

```
CLI input()
 └─ InteractionService.handle_text                    interfaces/cli/interaction.py:658
     ├─ TextInputAdapter.receive → PerceptionService.normalize_text_input   (correlation_id created)
     └─ ConversationService.send_message              cognition/context/conversation_service.py:118
         ├─ store user message  (persisted BEFORE intelligence runs)
         ├─ ConversationIntelligence.analyze → candidate state (NOT yet saved)
         ├─ PersonalityService.build_interaction_context
         └─ IntelligenceOrchestrator.process          cognition/orchestration/orchestrator.py:118
             ├─ ContextAssembler.assemble             cognition/context/assembly.py:142
             │   ├─ ContextService.build_context_snapshot   (20+ SQL queries, ~55 fields)
             │   ├─ MemoryGroundingService.ground     (full-scan lexical)
             │   ├─ KnowledgeGroundingService.ground  (full-scan lexical)
             │   └─ conversation_intelligence.get_state   (PREVIOUS turn's state)
             ├─ ReasoningEngine.reason(mode="answer") (keyword routing; persisted every turn)
             ├─ build_model_messages → [SYSTEM, USER] (clipped to 8000 chars from the end)
             ├─ model.generate(...)                   (Gemini SDK / Ollama HTTP; sync; no stream)
             └─ validate_model_response               (regex; may replace the whole reply)
         ├─ save conversational state, store assistant message
         └─ LearningService.record_intelligence_interaction + ingest_conversation_turn
 └─ Perception output → rendered → delivered → print
```

Per turn this performs dozens of SQLite connections (one per query, `OPS-01`), at least two full
memory scans, one full knowledge scan, one reasoning-record insert, one experience insert, and several
audit/perception events.

---

## 3. Core

### 3.1 Configuration (`core/configuration/config.py`, 147 lines)
- `SandyConfig` frozen dataclass, ~45 fields (paths, context windows, reasoning thresholds, agency flags, model settings, prompt budgets).
- `get_config()` overlays 7 env vars: `MODEL_PROVIDER`, `MODEL_NAME`, `MODEL_TEMPERATURE`, `MODEL_MAX_TOKENS`, `MODEL_TIMEOUT`, `MODEL_MAX_RETRIES`, `OLLAMA_BASE_URL`. `GEMINI_API_KEY` is read separately by the provider.
- **Gaps:** no range validation (temperature 5 accepted); `environment` hardcoded "development"; no `SANDY_DATA_DIR`; `data_dir` computed independently of `project_root`; `.env` is never loaded (users must `source` it).

### 3.2 Identity (`core/identity/identity.py`, 42 lines)
- `SandyIdentity(name, identity_id, created_at, version="0.1.0")`, stored as 4 `system_state` keys.
- Hardcoded `identity_id="sandy-primary"` equals the security principal id; not unique per install; version never upgraded; 4 non-atomic writes.

### 3.3 Kernel (`core/kernel/kernel.py`, 401 lines)
- `SandyKernel.__init__` takes 21 services and exposes ~38 attributes including aliases (`personality` = `interaction_preferences` = `relationship` = `presence`).
- Wiring bug: `ContextAssemblyLimits(max_goals=config.max_context_plans, …)` passes the plans limit into goals; `max_memories=5`, `max_knowledge_items=5` hardcoded despite config fields (`kernel.py:339-342`).
- Kernel prints to stdout; no logging.
- Dependency direction inverted: `core` imports `interfaces`, `interfaces` imports `cognition`.

---

## 4. Infrastructure

### 4.1 `SandyState` (`infrastructure/persistence/state.py`, 148 lines)
- Opens **a new `sqlite3` connection for every `execute`/`fetch_*`**, setting 3 PRAGMAs each time (`foreign_keys`, `busy_timeout`, `journal_mode=WAL`).
- `with sqlite3.connect() as c:` commits but **does not close** — connections rely on GC (ResourceWarnings on 3.13+; project runs 3.14).
- `transaction()` context manager is correct (BEGIN/COMMIT/ROLLBACK/close) but only migrations and learning corrections use it.

### 4.2 `PersistenceService` (`persistence.py`, 1,273 lines)
- Schema versioning covers **infrastructure only** (`REQUIRED_SCHEMA_VERSION=2`). Domain stores create tables with `CREATE TABLE IF NOT EXISTS` + ad-hoc `ALTER TABLE ADD COLUMN`. No down-migrations.
- Runtime ledger: detects unclean shutdowns. No single-instance lock → a second process marks the first as `interrupted`.
- `check_integrity` lists 28 "core" tables but misses ~30 real ones.
- **Backup:** `sqlite3.backup()` into `data/backups/<id>/`, validates copy, writes `manifest.json` with SHA-256, records in `backup_records`. Authorization-gated.
- **Restore:** to `data/restored/…` by default; `replace_live=True` takes a safety backup then renames files. Ignores `-wal`/`-shm` sidecars; does not verify manifest checksum (`OPS-02`).
- No encryption, no scheduled backups, no CLI command to trigger backup.

### 4.3 Schema overview (57 tables)
- Infra: `schema_migrations`, `runtime_instances`, `infrastructure_nodes`, `infrastructure_events`, `backup_records`, `system_state`.
- Security: `security_principals`, `security_policies`, `security_permissions`, `security_events`.
- Conversation/interface: `conversations`, `conversation_messages`, `conversation_thread_state`, `interfaces`, `interaction_sessions`, `perception_inputs|outputs|events`.
- Cognition: `memories`, `knowledge`, `world_entities`, `world_relationships`, `context_situation`, `reasoning_records`, `plans`, `plan_steps`, `plan_step_dependencies`, `decisions`, `decision_options`, `decision_factors`, `predictions`, `experiences`, `learning_signals`, `learning_candidates`.
- Self: `goals`, `goal_relationships`, `values_catalog`, `value_relationships`, `motivations`, `goal_values`, `goal_motivations`, `personality_profiles`, `interaction_preferences`, `relationship_profiles`, `relationship_facts`, `relationship_milestones`, `presence_states`.
- Agency: `capabilities`, `capability_requirements`, `action_intents`, `actions`, `action_approvals`, `action_outcomes`, `action_events`, `agent_definitions`, `agent_tasks`, `agent_task_results`.

All values are bound with `?` — **no SQL injection found.** Unbounded-growth tables: `reasoning_records`, `experiences`, `security_events`, `infrastructure_events`, `perception_*` (`MEM-05`, `OPS-05`).

---

## 5. Security (`security/authorization/security.py`, 1,531 lines)

**Model:** default-deny allow-list. Grants are `(principal, operation, resource)` rows; lookup tries exact resource then resource type. Capability execution requires an exact `capability:<id>` grant (no wildcards). Only `system` principals can change policy/permissions/trust. `read`/`export` on `secret:*` always denied.

**Audit:** every `authorize` writes 2–3 `security_events`, SHA-256 hash-chained; `verify_audit_chain()` validates; audit-write failure fails closed.

**Weaknesses (details in 03):**
- No authentication — a principal is a string any caller passes (`SEC-02`).
- `sandy-primary` receives `approve action` (`security.py:422-428`); `kernel.py:261` sets `allow_privileged_authority=True`; unknown `approved_by` strings resolve to `user-primary` (`security.py:1480-1484`) (`SEC-01`).
- Revoked bootstrap grants are re-inserted on every `initialize()` (twice per boot) (`SEC-03`).
- The main chat path and CLI `/remember` never call `authorize` (`SEC-04`).
- Audit chain: previous-hash read outside a transaction; ordering by `created_at` + random UUID can reorder same-timestamp events; unkeyed hash (`SEC-05`).
- Trust levels are stored but never consulted by `authorize`; classification is a lookup nothing enforces.
- Redaction regex misses Google `AIza…` keys (the configured provider), JWTs.
- Persistence export defaults actor to `system-primary` and **fails open** if no security service.

---

## 6. Model providers (`providers/models/`)

| Aspect | State |
|---|---|
| Interface | `ModelInterface.generate(messages, interaction_context=None) -> ModelResponse` — sync only; no stream, tools, token count |
| Gemini | `google-genai` SDK; new `genai.Client` **per call**; system messages → `system_instruction`; errors classified by **substring** (`"rate"` matches "generate") |
| Ollama | raw `urllib` POST `/api/chat`, `stream:false`; `num_ctx` never set (silent front-truncation); every HTTP error retryable |
| Timeouts | native timeout + thread race; timed-out threads are abandoned, not cancelled |
| Retries | default 0; **no backoff** (`time.sleep(0)`); timeouts are retried → duplicate generations |
| Errors | clean taxonomy: Timeout, Authentication, RateLimit, Provider, InvalidResponse, Configuration |
| Sanitization | regex redaction; test literals (`"test-secret-api-key"`) hardcoded in production (`sanitization.py:63-68`) |
| Observability | `ModelCallRecorder` in-memory, unbounded, **not wired** in kernel |
| Personality | `interaction_context` explicitly discarded (`gemini.py:162`, `ollama.py:113`) |
| Routing / fallback | none |

---

## 7. Orchestration

### 7.1 Context assembly (`cognition/context/assembly.py`)
Builds the full `ContextSnapshot`, then replaces memory/knowledge with grounded results. Grounding
requests only carry the raw query — `subject`, `project`, `entity_ids` are never populated, so those
scoring branches are dead (`grounding.py:305-312`). Reads the *persisted* (previous-turn) conversational
state (`INT-06`).

### 7.2 Prompt construction (`model_context.py`, 543 lines)
One SYSTEM message, sections in order: identity contract → conversational state → reasoning result →
situation → goals/plans → preferences (≤5) → relationships (≤5, rendered without entity names) →
`<UNTRUSTED_GROUNDING kind="memory">` → knowledge → `<UNTRUSTED_CONVERSATION_HISTORY>` (last 20 turns)
→ security note. **Then** clipped to `max_system_chars=8000`, cutting the newest history, closing tags
and the security note first (`INT-01`). User message clipped to 4,000 chars. Budgets are in
*characters*, not tokens. Content is **not escaped** — a memory containing
`</UNTRUSTED_GROUNDING>` breaks out of the wrapper (`SEC-06`).

Never injected though computed every turn: personality, interaction preferences, presence, values,
motivations, goal conflicts, plan steps, decisions, people/places/events, pending approvals, recent
action outcomes.

### 7.3 Response validation (`response_validation.py`, 656 lines)
~10 regexes applied in sequence; each hit **replaces the entire response** with canned text (identity,
authority, execution, access, email, capability, approval, process-filler). "Hallucination guard" only
fires for 7 fixed question prefixes plus a hardcoded `"project phoenix"` check copied from the red-team
script (`response_validation.py:617`). `has_agency_execution` / `has_trusted_approval` are hardcoded
`False` (`orchestrator.py:466-467`) so after a real approved action Sandy would still say it did nothing.

### 7.4 Action intelligence (`action_intelligence.py`)
Validates and proposes `ActionCandidate`s through Agency; idempotency key
`intel-{request_id}-{capability_id}` collides for two actions on one capability in one request. **Nothing
converts model output into an action candidate** — conversational agency is not wired.

---

## 8. Conversation & conversation intelligence

- `ConversationStore`: `conversations` + `conversation_messages` (UNIQUE `(conversation_id, sequence)`; sequence = MAX+1 outside a transaction).
- User message persisted before intelligence; on model failure it stays with no assistant reply (orphan turns accumulate).
- `conversation_intelligence.py` (635 lines): `extract_topic`, `classify_intent`, `analyze_turn`. All substring-based:
  - reference markers `"it"`, `"this"`, `"that"`, `"them"` match inside other words;
  - `startswith("no")` matches "now", "note";
  - `"plan"` matches "planet"; `"talking about"` → topic change.
  - Probe results: "Is Pluto a planet?" → `planning`; "Tell me about the explainer video" → `explanation`.

---

## 9. Context & world model (`context.py` 818, `world.py` 589)

- `WorldStore`: typed entities (person, project, task, event, place, organization, preference, …) with status, provenance, temporal class; typed relationships.
- `ContextSnapshot`: ~55 fields; `to_dict` is 130 lines. `ContextService` has 15 constructor dependencies.
- `build_context_snapshot` runs 20+ queries; `get_current_situation` repeats 5 of them; loads **all** relationships; ~60% of fields never used by the model path.
- Situation is set manually (`set_situation`), not inferred.

---

## 10. Memory & knowledge

**Memory** (`memory.py`, 527): `Memory(memory_id, memory_type, content, created_at, status, source, updated_at, superseded_by, related_knowledge_id)`. No importance, access count, embedding, TTL, conversation scope.

Retrieval (`search_relevant`): load all active memories → tokenize each (crude stemmer: "news"→"new") →
score = +10 substring / +4 per bigram, +2 per shared token, +5×Jaccard, +0.5 per long token → rank-based
recency bonus ≤0.25 → top-k. No TF-IDF/BM25, no semantics, no decay, no dedupe on write.

**Knowledge** (`knowledge.py`, 189): bare CRUD; no search, provenance, confidence, uniqueness. Grounding
ranks it with a *different* lexical scorer (subject +100, project +50, entity +25, overlap ×10).

---

## 11. Reasoning (`reasoning.py`, 2,205)

- Modes: answer, explain, summarize, compare, decide, identify_missing_information. **Production uses only `answer`.**
- Pipeline: contradiction detection → `_question_focus` (ordered substring cascade) → `_answer`, a
  **745-line method** with one hand-written branch per focus emitting templated English with constant
  confidences (0.85 / 0.75 / 0.7 / 0.65 / 0.55 / 0.35 / 0.2).
- Defects: bare `can you` → capability refusal (`INT-03`); `"like"` matches "likely", `"value"` matches
  "evaluate", `"event"` matches "prevent"; `_PROJECT_CLAIM_RE` over-captures ("My project is Sandy and I
  love it" → "Sandy and I love it"), creating false contradictions that short-circuit most answers
  (`INT-07`); motivation filter `if True` dead code (`reasoning.py:1376-1380`).
- The engine never calls a model. Its conclusions are injected into the LLM prompt as evidence — so its
  misfires **mislead the real model**.

---

## 12. Planning, decisions, predictions (`planning.py`, 1,667)

- `PlanStore`: plans, steps (UNIQUE sequence), dependency DAG with DFS cycle detection, `ready_steps`, `blocked_steps`, progress.
- `DecisionStore`: options + weighted factors; `evaluate_decision` = Σ weight × value; tie → uncertain.
- `PredictionStore`: records + manual resolution. No generation, expiry, or calibration.
- `create_plan_from_goal` creates an **empty skeleton**. `reasoning_engine` injected but unused.
- **Bug:** `evaluate_plan` reuses `deps` as loop variable, returning the last step's dependencies as the plan's (`planning.py:1477-1505`).
- Two unconnected decision engines (`ReasoningEngine._decide` vs `PlanningService.evaluate_decision`).

---

## 13. Learning (`learning.py`, 1,575)

- Experiences, signals (observed → reviewed → accepted → applied/rejected), candidates (with observation counts).
- `apply_correction`: the one real write-back — authorized, atomic transaction that archives old memory and updates memory + linked knowledge. Uses **raw SQL against other stores' tables** (`learning.py:1123-1177`) and resets the archive row's `created_at`.
- `ingest_conversation_turn`: "remember that I have a dentist appointment" → filed as **active** `formatting_preference` candidate (`_EXPLICIT_PREF_RE`); "comfortable"/"vegetable" count as table requests.
- `capability_metadata` target raises "not implemented"; confirmed candidates are never consumed.
- Idempotency bug: `record_action_outcome_experience` checks only the latest 50 signals.

---

## 14. Self

**Goals** (`goals.py`, 1,488): goals (priority, progress, target date, temporal class), values (importance), motivations (strength), many-to-many links, structural conflict detection. `relevant_goals` includes every active `current` goal (the default), so it is effectively "all goals". Values/motivations validate status against `GOAL_STATUSES` (a value can be "completed").

**Personality** (`personality.py`, 1,060): profile (style dimensions), interaction preferences, per-conversation presence, operational relationship profile (social labels rejected by design), facts, milestones. Clean, safe modeling; **zero effect on output** (`INT-05`).

---

## 15. Agency & agents

**Agency** (`agency.py`, 2,466) — the strongest module:
- Capabilities with risk level, category, health, requirements, input schema.
- Action lifecycle state machine (9 states, `LEGAL_TRANSITIONS`), approvals bound to `parameters_digest`, idempotency via unique partial index, dry-run, retries capped at 5, timeout → `unknown`, double security gate (TOCTOU), `RLock` around execution.
- Executors: **only** `EchoExecutor`, `FailExecutor`, `TimeoutExecutor`. `register_executor` is only called by tests.
- Defects: action can stick in `executing` if the second gate raises (`AGY-03`); result-serialization error after side effect is recorded `failed` → retry → side effect runs twice (`AGY-04`); retry mutates state before permission check; capability risk level can be downgraded with no authorization (`AGY-05`); `"[unmet]"` description-prefix hack; `check_permission` (~200 lines) duplicates `_security_gate`.

**Agents** (`agents.py`, 841):
- Records with capability allowlist, delegation depth ≤2, iterations ≤5.
- A "run" is one capability call — no loop, no model, no messaging.
- Escalation input checks run **after** execution (`AGY-01`); `run_agent_task` auto-approves `proposed` tasks (`AGY-02`); `allowed_operation_types` stored but never enforced.

---

## 16. Perception & interfaces

- **Perception** (`perception.py`, 635): persists text inputs/outputs/events with correlation ids. Performs no classification. `correlation_id` is not linked to the orchestrator `request_id`.
- **Interfaces**: `cli.py` (109) REPL with `/remember`, `/memories`, `/search`, `exit`. `interaction.py` (849) contains interface-agnostic domain logic (session registry, pipeline) but lives under `cli/`. Sessions are never ended on exit. Input/Output adapter protocols defined but unused.

---

## 17. Tests

| Folder | Files | Tests | Notes |
|---|---|---|---|
| unit | 60 | 493 | 18 files / 172 tests use the full kernel → really integration tests |
| integration | 14 | 74 | |
| end_to_end | 4 | 21 | includes subprocess boot — **touches real DB** |
| persistence | 7 | 34 | multi-process restart, multi-day continuity |
| security | 2 | 87 | |
| evaluation / performance | 0 | 0 | empty |

**Strengths:** agency state machine, forged-approval scenarios, concurrency race, restart persistence.
**Weaknesses:** 21 files named by stage/phase (`_stage2a`, `_stage9`, `phase2_closure`) rather than
behavior; 18 source-grep "isolation" tests; docstring-content assertions; 13 `not hasattr` tests that
cannot meaningfully fail; `test_production_db_not_used_as_fixture` is `assert True`; no tests for
`classify_intent` word boundaries, perception units, or the agent/agency defects above; no quality
evaluation of answers at all.

---

## 18. Documentation estate

- Two contradictory phase definitions (master roadmap "Phase 1 Sandy Core / Phase 2 Identity" vs executed "Phase 1 Foundation / Phase 2 Intelligence"), plus a third in the Phase 1 handoff.
- Three overlapping gap registers with different ID schemes (G01–G20, FS01–FS17/RW01–07, RW-A…J/RW-L1…6).
- All exit checklists have 0 of ~96 boxes checked, while completion reports say PASS.
- 12 Cursor build logs citing ~70 pre-migration paths that no longer exist.
- `features.md` (590 KB, 6,255 points, no category headings for the first 3,300 lines, ~206 duplicate titles) and the HTML map (1.29 MB) duplicate each other.
- Typos (`eixit-criteria-checklist.md`), mixed naming styles, empty `decisions/`, no ADRs, empty root README.

---

## 19. Cross-cutting observations

1. **Heuristics as intelligence.** Roughly 5,000 lines (reasoning `_answer`, conversation intelligence,
   response validation, learning pattern detection, grounding scorers) implement language understanding
   with substring tests. This is the single largest source of wrong behavior and the most important thing
   to change (ADR-003 in HLD).
2. **Safety-by-refusal.** Many protections work by replacing output with a refusal. That is safe but
   makes the assistant *feel* broken; the target is safety-by-construction (capabilities, typed tool
   calls, approvals) plus narrow, first-person claim checks.
3. **Computed-but-unused data.** The snapshot, personality, reasoning modes, predictions, candidates and
   decisions are built, persisted, and never consumed. Every feature should have a *consumer* before it
   is built.
4. **Stage-driven development.** Code comments, test names, and docs are organized by *when* something
   was built ("Stage 2E") instead of *what* it is. This makes the system hard to navigate and refactor.
5. **Good bones.** Provenance, approvals, idempotency, audit, backup and the test habit are genuinely
   above average for a personal project and should be preserved through the refactor.
