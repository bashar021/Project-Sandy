# Sandy Phase 1 — Goals / Values / Motivation Report

## 1. Executive Summary

| Item                    | Result                                              |
| ----------------------- | --------------------------------------------------- |
| Layer                   | **Goals / Values / Motivation — Initial — Phase 1** |
| Baseline before changes | 101 passed                                          |
| Final test count        | 128                                                 |
| Passed                  | 128                                                 |
| Failed                  | 0                                                   |
| Kernel launch           | PASS                                                |
| Two-process persistence | PASS                                                |
| Assessment              | **COMPLETE**                                        |

This layer provides persistent, explicit, inspectable goals, values, and motivations. It does **not** invent goals from conversation, does **not** infer psychology, and does **not** plan or execute actions.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 128 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

---

## 2. Scope

Implemented:

- Goal / Value / Motivation models with validation + serialization
- CRUD + lifecycle (pause/complete/cancel/archive)
- Priority (0–100) and progress (0.0–1.0)
- Provenance + temporal class aligned with World Model vocabularies
- Goal↔value, goal↔motivation, goal↔goal, value↔value relationships
- Deterministic conflict detection for explicit conflicts
- ContextSnapshot additive sections
- Reasoning consumption of structured goals/values/motivations
- Kernel integration
- Inspection APIs (`explain_goal`, `explain_value`)
- Comprehensive tests including restart and no-hallucination

---

## 3. Architecture

```text
State / SQLite
 ├─ Identity / Memory / Knowledge / Conversation / World Model
 ├─ GoalsService (GoalStore / ValueStore / MotivationStore)
 ├─ ContextService ──builds──► ContextSnapshot
 │                              (+ user_goals / important_values /
 │                               relevant_motivations / goal_conflicts)
 └─ ReasoningEngine ◄──consumes── ContextSnapshot
Kernel coordinates all of the above
```

Dependency safety:

- Goals does **not** depend on Reasoning
- Context optionally depends on GoalsService
- Reasoning consumes snapshot fields only
- No circular imports

World-model `active_goals` (`WorldEntity`) remains unchanged. Structured goals appear as `user_goals`.

---

## 4. Goal Model

Fields:

- `goal_id`, `name`, `description`
- `status`: `active|paused|completed|cancelled|archived`
- `priority`: integer 0–100 (explicit, not auto-calculated)
- `source`: `conversation|memory|knowledge|explicit|system`
- `temporal_class`: `current|recent|historical|upcoming`
- `progress`: float 0.0–1.0
- `target_date` optional
- `related_entity_ids` optional world-entity links
- `related_focus` optional focus substring link
- `created_at`, `updated_at`

Lifecycle APIs: create/update/delete + status/progress/priority updates.

---

## 5. Value Model

Fields:

- `value_id`, `name`, `description`
- `importance`: integer 0–100 (structured importance, not psychological measurement)
- `source`, `status`, timestamps

Values are created explicitly. No automatic invention from conversation.

---

## 6. Motivation Model

Fields:

- `motivation_id`, `description`
- `source`, `strength` (0–100), `status`, timestamps

Boundaries:

- Motivations are explicit records only
- No emotion/personality/unconscious-intent inference
- Missing motivation ⇒ “No motivation is currently recorded.”

---

## 7. Relationships

| Link              | Storage               | Notes             |
| ----------------- | --------------------- | ----------------- | ----------- | -------------- | ----------- |
| goal → value      | `goal_values`         | cascade on delete |
| goal → motivation | `goal_motivations`    | cascade on delete |
| goal → goal       | `goal_relationships`  | `supports         | depends_on  | conflicts_with | related_to` |
| value → value     | `value_relationships` | `conflicts_with   | related_to` |

Duplicate links rejected. Invalid foreign keys rejected.

---

## 8. Context Integration

`ContextSnapshot` additive fields (defaults preserve old callers):

- `user_goals`
- `important_values`
- `relevant_motivations`
- `goal_conflicts`

Relevance is deterministic:

- active + `temporal_class=current`
- linked to active project/task entity IDs
- `related_focus` matches current focus
- upcoming + target_date
- explicitly requested IDs

No semantic similarity.

---

## 9. Reasoning Integration

Reasoning can now:

- answer priority / values / motivation questions from snapshot fields
- use structured goal priorities and important values in `decide`
- surface `goal_conflicts` as contradictions (`conflicted` when material)

Reasoning never invents motivations or values.

---

## 10. Conflict Detection

Supported:

- explicit goal `conflicts_with`
- explicit value `conflicts_with`
- goals aligned to both sides of a value conflict

Not supported:

- philosophical/inferred value conflicts
- silent conflict resolution

---

## 11. Persistence

SQLite tables in existing `sandy.db` via `SandyState`:

- `goals`
- `values_catalog`
- `motivations`
- `goal_values`
- `goal_motivations`
- `goal_relationships`
- `value_relationships`

Indexes on status/priority/importance. Initialization is idempotent.

Two-process restart test verified goals, values, motivations, links, and relationships survive process exit/reload.

---

## 12. User Control

APIs support create/update/pause/complete/cancel/archive, priority/progress/importance/strength edits, attach/detach links, and inspect via:

- `explain_goal(goal_id)`
- `explain_value(value_id)`

No silent modifications.

---

## 13. Security / Privacy

- No speculative psychological inference
- No autonomous goal invention from chat
- Provenance required and preserved
- Explanations use only recorded structured metadata

---

## 14. Tests

Categories covered:

- Goal/value/motivation models + validation
- Lifecycle / priority / relationships / conflicts
- Context integration + no auto-creation from conversation
- Reasoning integration + no-hallucination
- Persistence/restart + user control
- Kernel/regression

---

## 15. Test Results

```text
128 passed
0 failed
```

Command:

```bash
.venv/bin/python -m pytest tests -q
```

---

## 16. Regression Results

| Layer                 | Result |
| --------------------- | ------ |
| Identity              | PASS   |
| Memory                | PASS   |
| Knowledge             | PASS   |
| Conversation          | PASS   |
| Context & World Model | PASS   |
| Reasoning             | PASS   |
| Kernel                | PASS   |

No existing tests removed or weakened.

---

## 17. Files Added / Modified

### Added

| File                                     | Purpose                                               |
| ---------------------------------------- | ----------------------------------------------------- |
| `src/sandy/goals.py`                     | Models, stores, GoalsService, conflicts, explain APIs |
| `tests/test_goals_model.py`              | Goal validation/lifecycle                             |
| `tests/test_goals_values_motivations.py` | Value/motivation CRUD                                 |
| `tests/test_goals_relationships.py`      | Links + cascade                                       |
| `tests/test_goals_priority.py`           | Priority ordering                                     |
| `tests/test_goals_context.py`            | ContextSnapshot integration + no auto goals           |
| `tests/test_goals_no_hallucination.py`   | Mandatory no-invention tests                          |
| `tests/test_goals_conflicts.py`          | Explicit conflict detection                           |
| `tests/test_goals_reasoning.py`          | Reasoning consumption                                 |
| `tests/test_goals_persistence.py`        | User control + two-process restart                    |
| `docs/GOALS_VALUES_MOTIVATION_REPORT.md` | This report                                           |

### Modified

| File                       | Why                                            |
| -------------------------- | ---------------------------------------------- |
| `src/sandy/context.py`     | Additive snapshot fields + GoalsService wiring |
| `src/sandy/kernel.py`      | Expose/initialize GoalsService                 |
| `src/sandy/config.py`      | Importance/priority thresholds                 |
| `src/sandy/reasoning.py`   | Consume goals/values/motivations/conflicts     |
| `tests/conftest.py`        | Goals fixtures                                 |
| `tests/test_regression.py` | Goals coexistence asserts                      |

---

## 18. Known Limitations

Intentionally deferred:

- autonomous goal generation
- advanced motivation/value inference
- planning / scheduling
- tool execution / agency
- learning from outcomes
- advanced value reasoning
- multi-agent behavior
- semantic relevance retrieval

---

## 19. Definition of Done

- [x] Goals / Values / Motivations implemented with validation + serialization
- [x] CRUD, lifecycle, progress, priority, temporal class
- [x] Relationships persisted and validated
- [x] Context integration without duplication/redesign
- [x] Reasoning can consume priorities/values/motivations safely
- [x] SQLite persistence + restart
- [x] No autonomous invention / no speculative psychology
- [x] Full suite green (128)
- [x] Report accurate

---

## 20. Final Assessment

```text
Goals / Values / Motivation — Initial — COMPLETE
```
