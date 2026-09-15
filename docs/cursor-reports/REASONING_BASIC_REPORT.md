# Sandy Phase 1 — Reasoning Basic Report

## 1. Executive Summary

| Item                                                        | Result                                  |
| ----------------------------------------------------------- | --------------------------------------- |
| Layer                                                       | **Reasoning — Basic/Initial — Phase 1** |
| Implementation status                                       | Complete for Phase 1 basic scope        |
| Baseline before changes                                     | 72 passed                               |
| Final test count                                            | 101                                     |
| Passed                                                      | 101                                     |
| Failed                                                      | 0                                       |
| Kernel launch                                               | PASS                                    |
| Persistence / restart                                       | PASS                                    |
| Regression (Identity/Memory/Knowledge/Conversation/Context) | PASS                                    |
| Assessment                                                  | **COMPLETE**                            |

This is **not** advanced reasoning. It is a deterministic, inspectable, persistent Phase 1 reasoning layer that consumes existing `ContextSnapshot` data and produces structured conclusions without hidden chain-of-thought.

### Final verification

```bash
.venv/bin/python -m pytest tests -v
# 101 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

---

## 2. Scope

Implemented:

- Reasoning requests / results
- Modes: `answer`, `explain`, `summarize`, `compare`, `decide`, `identify_missing_information`
- ContextSnapshot integration
- Evidence references
- Assumptions, uncertainty, confidence
- Contradiction detection
- Missing-information detection
- Basic prioritization / bounded decisions
- Reasoning history persistence
- Kernel integration
- Safe explanation/inspection API
- Comprehensive tests + regression

Not claimed:

- Full Phase 1 completion of Sandy overall
- LLM-backed reasoning
- Autonomous planning / tool execution

---

## 3. Architecture

```text
State
 → Identity / Memory / Knowledge / Conversation / World Model
 → Context Service
 → ContextSnapshot
 → ReasoningEngine
 → ReasoningResult (+ ReasoningStore)
 → Kernel orchestration
```

Reasoning sits **above** Context and does not duplicate World Model / Context persistence logic.

Primary module: `src/sandy/reasoning.py`

Kernel exposes:

- `kernel.context`
- `kernel.reasoning` (`ReasoningEngine`)
- `kernel.reasoning_store` (`ReasoningStore`)

---

## 4. Reasoning Models

### `ReasoningRequest`

- `reasoning_id`
- `mode`
- `question`
- `context` (`ContextSnapshot`)
- `constraints` (JSON-serializable dict)
- `created_at`

Validation rejects empty questions, invalid modes, non-snapshot context, and non-dict/non-JSON constraints.

### `ReasoningResult`

- `reasoning_id`, `status`, `mode`, `question`
- `conclusion`, `confidence`
- `assumptions`, `evidence`, `uncertainties`
- `contradictions`, `missing_information`, `decision_factors`
- `created_at`, `completed_at`

Statuses: `completed` | `needs_information` | `conflicted` | `failed`

### `ReasoningEvidence`

- `source_type`, `source_id`, `field`, `fact`, `relevance`

Allowed source types: `identity`, `conversation`, `memory`, `knowledge`, `world_entity`, `relationship`, `current_situation`, `constraint`

No `chain_of_thought` field exists anywhere.

---

## 5. Reasoning Modes

| Mode                           | Behavior                                                                   |
| ------------------------------ | -------------------------------------------------------------------------- |
| `answer`                       | Grounded answers from snapshot/situation; otherwise `needs_information`    |
| `explain`                      | Concise structured explanation from known situation/entities/relationships |
| `summarize`                    | Deterministic summary of identity/situation/world/conversation facts       |
| `compare`                      | Compares only explicitly shared attributes in `constraints.items`          |
| `decide`                       | Bounded option selection via deterministic prioritization                  |
| `identify_missing_information` | Distinguishes known vs missing required facts                              |

---

## 6. Context Integration

`ReasoningEngine.reason(request)` consumes `request.context: ContextSnapshot`.

Uses:

- identity
- conversation / recent messages (scoped by snapshot)
- active projects/tasks/goals
- people/preferences/places/organizations/events
- relationships
- current situation

Does **not** independently re-query WorldStore for facts already represented in the snapshot.

Conversation isolation is preserved because snapshots are conversation-scoped when built that way.

---

## 7. Evidence Model

Evidence references structured context identifiers rather than inventing support.

Examples:

- `current_situation` + entity id + `active_project`
- `world_entity` + entity id + `name`
- `relationship` + relationship id + `relationship_type`
- `conversation` + message id + `content`
- `identity` + identity id + `name`
- `constraint` + option id + `name`

If no evidence exists, results either omit evidence or return `needs_information`.

---

## 8. Uncertainty Model

Uncertainty is explicit:

- `uncertainties` list
- `assumptions` list
- `missing_information` list
- `confidence` in `[0.0, 1.0]`

Confidence is a **Phase 1 heuristic indicator**, not a calibrated probability.

Defaults (configurable via `SandyConfig`):

- completed ≈ `0.85`
- needs_information ≈ `0.2`
- conflicted ≈ `0.35`

---

## 9. Contradiction Detection

Deterministic checks over supplied snapshot/constraints:

- multiple projects with `temporal_class=current`
- situation `active_project` with `status=completed`
- same entity type+name with conflicting statuses
- same event name marked both `upcoming` and `historical`
- explicit `constraints["contradictions"]`

Material contradictions yield status `conflicted` and reduced confidence.

Unrelated distinct entities do not create false contradictions.

---

## 10. Decision / Prioritization

`decide` ranks `constraints.options` using only:

- explicit `prefer` / `avoid`
- alignment with active goals/projects/focus
- declared criteria matches
- upcoming event name relevance

No scheduling, execution, or autonomous planning.

Ties or unsupported options return `needs_information`.

---

## 11. Persistence

Table: `reasoning_records` in existing `sandy.db` via `SandyState`.

Columns store structured metadata only (JSON for list fields).

Indexes:

- `idx_reasoning_records_created`
- `idx_reasoning_records_mode_status`

`ReasoningStore`:

- `initialize()` (idempotent)
- `save()`
- `get()`
- `list_recent(limit, mode=, status=)`

Malformed JSON fails with `ReasoningError` (no silent corruption).

Restart verified by two-process test.

---

## 12. Kernel Integration

`create_kernel()` wires:

1. ContextService
2. ReasoningStore
3. ReasoningEngine (auto-persist enabled)

`start()` initializes reasoning storage.

`python -m src.sandy.kernel` remains valid.

---

## 13. Security / Privacy

- No hidden chain-of-thought stored
- No chain-of-thought API field
- `explain_reasoning()` returns structured metadata + concise user-facing explanation only
- Deterministic offline engine; no network / API keys required

---

## 14. Tests

New reasoning coverage includes:

- request/result validation + serialization
- all modes
- contradiction / no-hallucination
- prioritization
- evidence / context isolation
- persistence + restart
- kernel integration
- regression coexistence

---

## 15. Test Results

Command:

```bash
.venv/bin/python -m pytest tests -q
```

Result:

```text
101 passed
```

Selected reasoning tests:

| Test                                                           | Result |
| -------------------------------------------------------------- | ------ |
| `test_valid_reasoning_request`                                 | PASS   |
| `test_empty_question_rejected`                                 | PASS   |
| `test_invalid_mode_rejected`                                   | PASS   |
| `test_invalid_context_rejected`                                | PASS   |
| `test_invalid_constraints_rejected`                            | PASS   |
| `test_result_confidence_bounds_and_serialization`              | PASS   |
| `test_answer_from_available_context`                           | PASS   |
| `test_answer_needs_information_when_no_project`                | PASS   |
| `test_answer_does_not_infer_unsupported_fields`                | PASS   |
| `test_answer_assumptions_and_uncertainty_when_partial_context` | PASS   |
| `test_explain_from_context`                                    | PASS   |
| `test_summarize_preserves_facts_without_invention`             | PASS   |
| `test_compare_two_and_multiple_items`                          | PASS   |
| `test_compare_does_not_invent_attributes`                      | PASS   |
| `test_decide_with_clear_criteria`                              | PASS   |
| `test_decide_needs_information_without_support`                | PASS   |
| `test_identify_missing_information`                            | PASS   |
| `test_conflicting_current_projects_detected`                   | PASS   |
| `test_conflicting_statuses_detected`                           | PASS   |
| `test_unrelated_facts_do_not_create_false_contradictions`      | PASS   |
| `test_completed_situation_project_is_conflict`                 | PASS   |
| `test_prioritization_is_deterministic_and_constraint_aware`    | PASS   |
| `test_save_retrieve_list_and_idempotent_init`                  | PASS   |
| `test_malformed_serialized_data_fails_safely`                  | PASS   |
| `test_reasoning_survives_process_restart`                      | PASS   |
| `test_reasoning_uses_conversation_scoped_snapshot_only`        | PASS   |
| `test_active_project_task_goal_and_relationships_usable`       | PASS   |
| `test_kernel_reasoning_integration`                            | PASS   |
| `test_evidence_source_types_cover_core_context`                | PASS   |

---

## 16. Regression Results

| Area                          | Result |
| ----------------------------- | ------ |
| Conversation suite            | PASS   |
| Context & World Model suite   | PASS   |
| Identity / Memory / Knowledge | PASS   |
| Kernel module launch          | PASS   |
| `python -m src.sandy.kernel`  | PASS   |

No existing tests removed or weakened.

---

## 17. Files Added / Modified

### Added

| File                                        | Purpose                                                 |
| ------------------------------------------- | ------------------------------------------------------- |
| `src/sandy/reasoning.py`                    | Request/result/evidence, store, engine, explanation API |
| `tests/test_reasoning_request_result.py`    | Request/result validation                               |
| `tests/test_reasoning_answer.py`            | Answer + no-hallucination                               |
| `tests/test_reasoning_explain_summarize.py` | Explain/summarize                                       |
| `tests/test_reasoning_compare.py`           | Compare mode                                            |
| `tests/test_reasoning_decide_missing.py`    | Decide + missing info                                   |
| `tests/test_reasoning_contradictions.py`    | Contradiction detection                                 |
| `tests/test_reasoning_prioritization.py`    | Deterministic prioritization                            |
| `tests/test_reasoning_persistence.py`       | Store + restart                                         |
| `tests/test_reasoning_integration.py`       | Context/kernel/evidence integration                     |
| `docs/REASONING_BASIC_REPORT.md`            | This report                                             |

### Modified

| File                       | Why                                    |
| -------------------------- | -------------------------------------- |
| `src/sandy/kernel.py`      | Wire ReasoningEngine + ReasoningStore  |
| `src/sandy/config.py`      | Optional confidence defaults           |
| `tests/conftest.py`        | Reasoning fixtures                     |
| `tests/test_regression.py` | Reasoning coexistence + kernel asserts |

---

## 18. Known Limitations

Intentionally deferred:

- LLM / provider-backed reasoning generation
- Semantic NLP contradiction proving
- Automatic memory/knowledge extraction into reasoning
- Advanced probabilistic confidence calibration
- Planning, scheduling, tool execution, agency
- Multi-step deliberative search
- Learning from reasoning outcomes

Future extension point: optional model-assisted generation behind `ModelInterface`, without changing ReasoningResult persistence shape.

---

## 19. Definition of Done

- [x] Reasoning exists as its own layer
- [x] Consumes ContextSnapshot without duplicating Context
- [x] Kernel integrates Reasoning
- [x] Existing architecture intact
- [x] All Phase 1 modes work
- [x] Structured results with evidence/assumptions/uncertainty/confidence
- [x] Contradictions + missing information handled
- [x] Basic prioritization/decisions work
- [x] No unsupported fact invention in covered paths
- [x] SQLite persistence + restart
- [x] Idempotent DB init
- [x] No hidden chain-of-thought storage/exposure
- [x] Context/Conversation/Memory/Knowledge/Identity regressions pass
- [x] Kernel starts
- [x] Full suite passes (101)
- [x] Report accurate

---

## 20. Final Assessment

```text
Reasoning — Basic/Initial — Phase 1: COMPLETE
```

Sandy can now take a `ContextSnapshot`, run bounded deterministic reasoning modes, persist inspectable results, and expose safe explanations — ready for later Planning / Decision / Agency layers to consume.
