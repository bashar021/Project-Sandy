# Sandy Phase 1 — Context & World Model Report

## Executive Summary

| Item                  | Result                                                                                                                     |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Layer                 | Context & World Model — Initial                                                                                            |
| Implementation status | Complete for Phase 1 initial scope                                                                                         |
| Overall result        | PASS                                                                                                                       |
| Test count            | 72                                                                                                                         |
| Passed                | 72                                                                                                                         |
| Failed                | 0                                                                                                                          |
| Assessment            | **COMPLETE**                                                                                                               |
| Scope completed       | Structured world entities, relationships, current situation, context snapshots, persistence, isolation, kernel integration |

This layer extends the completed Conversation foundation with a persistent, deterministic World Model and Context assembly path. It does **not** claim full Phase 1 completion.

Conversation, Memory, Knowledge, and Identity remain separate concepts and are not collapsed into one store.

### Final verification

```bash
.venv/bin/python -m pytest tests -v
# 72 passed in 0.65s

python3 -m src.sandy.kernel
# Sandy is starting...
```

---

## Architecture Implemented

### World Model

`WorldStore` (`src/sandy/world.py`) persists structured entities and directed relationships in the existing Sandy SQLite database.

Supported entity types:

- `person`
- `project`
- `task`
- `goal`
- `preference`
- `event`
- `place`
- `organization`

### Entities

Each `WorldEntity` includes:

- `entity_id`
- `entity_type`
- `name`
- `description`
- `status`
- `source` (provenance)
- `temporal_class`
- `created_at`
- `updated_at`
- `observed_at` (optional)

### Relationships

Each `WorldRelationship` includes:

- `relationship_id`
- `source_entity_id`
- `relationship_type` (free-form validated non-empty string)
- `target_entity_id`
- `source` (provenance)
- `created_at`
- `updated_at`

Relationship types are not hard-coded to a fixed vocabulary so `owns`, `contains`, `supports`, `has_preference`, etc. remain extensible.

### Context

`ContextService` (`src/sandy/context.py`) is the orchestration/read API above the World Model. It does not call models, extract entities from chat, or reason.

### CurrentSituation

Derived from:

1. Explicit overrides in `context_situation` (focus, selected project/task/goal/location, notes)
2. Stored active world entities when overrides are absent

Unknown values remain `None`. Nothing is invented.

### ContextSnapshot

Serializable inspectable bundle for future Reasoning:

- identity
- current conversation + recent conversation messages (scoped by `conversation_id`)
- active projects/tasks/goals
- people, preferences, places, organizations
- recent events
- relevant relationships
- current situation
- snapshot `created_at`

### ContextService

Public responsibilities include:

- entity/relationship CRUD pass-through
- active/recent retrieval helpers
- situation override persistence
- `get_current_situation()`
- `build_context_snapshot()`

### Kernel integration

`SandyKernel` now coordinates:

- Identity
- Memory
- Knowledge
- Conversation
- Context (`ContextService` + `WorldStore`)

`create_kernel()` wires Context with Conversation for snapshot assembly.

### Memory / Knowledge / Conversation integration

| System       | Integration                                                                                       |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Memory       | Unchanged. Context does not auto-copy memories into entities.                                     |
| Knowledge    | Unchanged. Provenance may record `knowledge` as source when explicitly set.                       |
| Conversation | Snapshot can include one conversation’s recent messages. No automatic world extraction from chat. |

Preferred dependency direction preserved:

```text
State → Identity / Memory / Knowledge / Conversation / World Model → Context Service → ContextSnapshot
```

---

## Data Model

### `world_entities`

| Column         | Constraints              |
| -------------- | ------------------------ |
| entity_id      | TEXT PRIMARY KEY         |
| entity_type    | TEXT NOT NULL            |
| name           | TEXT NOT NULL            |
| description    | TEXT NOT NULL DEFAULT '' |
| status         | TEXT NOT NULL            |
| source         | TEXT NOT NULL            |
| temporal_class | TEXT NOT NULL            |
| created_at     | TEXT NOT NULL            |
| updated_at     | TEXT NOT NULL            |
| observed_at    | TEXT NULL                |

Indexes:

- `idx_world_entities_type_status (entity_type, status)`
- `idx_world_entities_updated (updated_at)`

### `world_relationships`

| Column                                                        | Constraints                                                         |
| ------------------------------------------------------------- | ------------------------------------------------------------------- |
| relationship_id                                               | TEXT PRIMARY KEY                                                    |
| source_entity_id                                              | TEXT NOT NULL, FK → world_entities(entity_id) **ON DELETE CASCADE** |
| relationship_type                                             | TEXT NOT NULL                                                       |
| target_entity_id                                              | TEXT NOT NULL, FK → world_entities(entity_id) **ON DELETE CASCADE** |
| source                                                        | TEXT NOT NULL                                                       |
| created_at                                                    | TEXT NOT NULL                                                       |
| updated_at                                                    | TEXT NOT NULL                                                       |
| UNIQUE(source_entity_id, relationship_type, target_entity_id) |                                                                     |

Indexes:

- `idx_world_relationships_source (source_entity_id)`
- `idx_world_relationships_target (target_entity_id)`

### Cascade / restrict policy

**Chosen policy: CASCADE**

Deleting an entity deletes all relationships where it is source or target. This prevents orphaned relationship rows.

Situation overrides referencing deleted entities use **ON DELETE SET NULL** so situation rows remain valid without dangling IDs.

### `context_situation`

Single-row explicit situation overrides (`id = 'current'`).

| Column              | Constraints                             |
| ------------------- | --------------------------------------- |
| id                  | TEXT PRIMARY KEY CHECK (id = 'current') |
| current_focus       | TEXT NULL                               |
| active_project_id   | TEXT NULL, FK ON DELETE SET NULL        |
| active_task_id      | TEXT NULL, FK ON DELETE SET NULL        |
| active_goal_id      | TEXT NULL, FK ON DELETE SET NULL        |
| current_location_id | TEXT NULL, FK ON DELETE SET NULL        |
| notes               | TEXT NULL                               |
| updated_at          | TEXT NOT NULL                           |

### Status vocabulary

`active`, `completed`, `paused`, `archived`, `cancelled`

### Provenance vocabulary

`conversation`, `memory`, `knowledge`, `explicit`, `system`

### Temporal class vocabulary

`current`, `recent`, `historical`, `upcoming`

---

## API

### `WorldStore`

- `create_entity`, `get_entity`, `require_entity`, `list_entities`, `update_entity`, `delete_entity`
- `create_relationship`, `get_relationship`, `list_relationships`, `delete_relationship`

### `ContextService`

- Entity/relationship pass-through methods
- `get_active_projects/tasks/goals`
- `get_people`, `get_preferences`, `get_places`, `get_organizations`
- `get_recent_events(limit=None)`
- `set_situation(...)`
- `get_current_situation()`
- `build_context_snapshot(conversation_id=None)`
- `ContextSnapshot.to_dict()`

### Config

- `SandyConfig.recent_events_limit` (default `5`)

---

## Context Construction

`build_context_snapshot(conversation_id)`:

1. Load identity fields from `SandyIdentity`
2. If `conversation_id` provided: load that conversation + short-term recent messages only
3. Load active projects/tasks/goals and other relevant entity lists via deterministic queries
4. Include relationships touching those entities
5. Attach `get_current_situation()`
6. Stamp `created_at`

No model calls. No inference. No fabricated entities.

---

## Current Situation

Construction order:

1. Load explicit overrides from `context_situation`
2. For project/task/goal/location:
   - use override entity if present and still exists
   - otherwise pick newest active entity of that type by `(updated_at, entity_id)`
3. `recent_activity` = newest recent event (by observed/updated/created)
4. `upcoming_event` = newest active event with `temporal_class=upcoming`
5. `current_focus` / `notes` come only from explicit overrides

Empty world ⇒ all fields `None` / empty lists.

---

## Provenance

Stored on entities and relationships as `source`.

Invalid sources are rejected at write time.

Snapshots retain provenance in serialized entity/relationship dicts.

No confidence scoring or inference engine.

---

## Persistence

World entities, relationships, and situation overrides live in the same `sandy.db` via `SandyState`.

Verified by two-process restart test:

1. Process 1 creates entities/relationships/situation/conversation, exits
2. Process 2 reloads DB, retrieves all, rebuilds snapshot successfully

---

## Isolation

| Concern                            | Behavior                                                  |
| ---------------------------------- | --------------------------------------------------------- |
| Conversation messages in snapshots | Scoped strictly to requested `conversation_id`            |
| World entities                     | Global shared world state (by design)                     |
| Project/task relationships         | Queried by entity ID; no cross-leak in relationship lists |
| Unrelated conversation text        | Excluded from other conversation snapshots                |

Global entities may appear in any snapshot because they represent the shared world. Conversation-specific transcript content does not mix.

---

## Tests

Command:

```bash
.venv/bin/python -m pytest tests -v
```

Result: **72 passed**, **0 failed**

| Test                                                                          | Purpose                      | Expected                        | Actual | Result |
| ----------------------------------------------------------------------------- | ---------------------------- | ------------------------------- | ------ | ------ |
| `test_create_each_entity_type[person-Bashar]`                                 | Create person                | Persisted person                | Pass   | PASS   |
| `test_create_each_entity_type[project-Project Sandy]`                         | Create project               | Persisted project               | Pass   | PASS   |
| `test_create_each_entity_type[task-Implement Context]`                        | Create task                  | Persisted task                  | Pass   | PASS   |
| `test_create_each_entity_type[goal-Complete Phase 1]`                         | Create goal                  | Persisted goal                  | Pass   | PASS   |
| `test_create_each_entity_type[preference-Prefers incremental implementation]` | Create preference            | Persisted preference            | Pass   | PASS   |
| `test_create_each_entity_type[event-Conversation Layer completed]`            | Create event                 | Persisted event                 | Pass   | PASS   |
| `test_create_each_entity_type[place-Home Office]`                             | Create place                 | Persisted place                 | Pass   | PASS   |
| `test_create_each_entity_type[organization-Personal Lab]`                     | Create organization          | Persisted organization          | Pass   | PASS   |
| `test_retrieve_entity_by_id`                                                  | Get by ID                    | Round-trip                      | Pass   | PASS   |
| `test_list_and_filter_entities`                                               | List/filter by type          | Deterministic filter            | Pass   | PASS   |
| `test_update_entity`                                                          | Update fields/timestamps     | updated_at advances             | Pass   | PASS   |
| `test_delete_entity`                                                          | Delete entity                | Removed                         | Pass   | PASS   |
| `test_duplicate_entity_id_rejected`                                           | Duplicate ID validation      | Rejected                        | Pass   | PASS   |
| `test_invalid_entity_type_rejected`                                           | Type validation              | Reject `alien`                  | Pass   | PASS   |
| `test_empty_name_rejected`                                                    | Name validation              | Reject empty                    | Pass   | PASS   |
| `test_create_retrieve_and_list_relationship`                                  | Relationship CRUD            | Works                           | Pass   | PASS   |
| `test_relationship_between_two_entities`                                      | Directed link                | Correct endpoints               | Pass   | PASS   |
| `test_missing_source_rejected`                                                | Missing source FK            | Error                           | Pass   | PASS   |
| `test_missing_target_rejected`                                                | Missing target FK            | Error                           | Pass   | PASS   |
| `test_duplicate_relationship_rejected`                                        | Unique triple                | Rejected                        | Pass   | PASS   |
| `test_delete_entity_cascades_relationships`                                   | Cascade policy               | Relationships removed           | Pass   | PASS   |
| `test_cross_entity_retrieval_remains_correct`                                 | No relationship leak         | Scoped links                    | Pass   | PASS   |
| `test_empty_relationship_type_rejected`                                       | Type validation              | Rejected                        | Pass   | PASS   |
| `test_active_project_retrieval_excludes_completed`                            | Active filter                | Completed excluded              | Pass   | PASS   |
| `test_active_task_and_goal_retrieval`                                         | Active task/goal             | Completed/archived excluded     | Pass   | PASS   |
| `test_archived_entities_handled`                                              | Archived preferences         | Excluded from active prefs      | Pass   | PASS   |
| `test_timestamps_exist_and_update_changes_updated_at`                         | Temporal metadata            | updated_at changes              | Pass   | PASS   |
| `test_deterministic_ordering`                                                 | Ordering                     | Stable ASC                      | Pass   | PASS   |
| `test_recent_events_retrieval`                                                | Recent window                | Newest N ascending              | Pass   | PASS   |
| `test_provenance_preserved`                                                   | Source storage               | Preserved                       | Pass   | PASS   |
| `test_invalid_provenance_rejected`                                            | Source validation            | Rejected                        | Pass   | PASS   |
| `test_context_snapshot_retains_provenance`                                    | Snapshot provenance          | Present in dict                 | Pass   | PASS   |
| `test_empty_situation_returns_cleanly`                                        | Empty situation              | All None                        | Pass   | PASS   |
| `test_active_entities_appear_in_current_situation`                            | Derived situation            | Active entities present         | Pass   | PASS   |
| `test_no_fabricated_information_in_situation`                                 | No hallucination             | None fields                     | Pass   | PASS   |
| `test_explicit_situation_overrides`                                           | Override persistence         | Honored                         | Pass   | PASS   |
| `test_snapshot_contains_identity_and_world`                                   | Snapshot contents            | Identity + world + conversation | Pass   | PASS   |
| `test_snapshot_is_serializable_and_deterministic`                             | Serialize/determinism        | Stable durable payload          | Pass   | PASS   |
| `test_snapshot_excludes_unrelated_conversation_data`                          | Conversation isolation       | No foreign messages             | Pass   | PASS   |
| `test_world_model_and_context_survive_process_restart`                        | Two-process restart          | Full reconstruction             | Pass   | PASS   |
| `test_two_projects_remain_isolated`                                           | Project isolation            | No link leak                    | Pass   | PASS   |
| `test_two_conversations_remain_isolated_in_snapshots`                         | Conversation isolation       | Separate transcripts            | Pass   | PASS   |
| `test_relationship_queries_do_not_leak_unrelated_entities`                    | Relationship scope           | No distant leak                 | Pass   | PASS   |
| `test_no_hallucination_when_world_is_empty`                                   | Empty snapshot               | No invented entities            | Pass   | PASS   |
| `test_end_to_end_world_model_and_snapshot`                                    | Realistic fixture            | Structured world retrieved      | Pass   | PASS   |
| Existing conversation suite (27 prior tests retained)                         | Conversation regression      | All still pass                  | Pass   | PASS   |
| `test_identity_memory_knowledge_conversation_and_context_coexist`             | Full stack coexistence       | All subsystems work             | Pass   | PASS   |
| `test_state_persistence_across_reload`                                        | Identity reload              | Same identity                   | Pass   | PASS   |
| `test_memory_crud`                                                            | Memory regression            | CRUD works                      | Pass   | PASS   |
| `test_knowledge_crud`                                                         | Knowledge regression         | CRUD works                      | Pass   | PASS   |
| `test_kernel_module_launch_still_works`                                       | Kernel factory               | Starts with context             | Pass   | PASS   |
| `test_python_module_entry_point`                                              | `python -m src.sandy.kernel` | Starts                          | Pass   | PASS   |

---

## Regression

| Check                                                     | Result |
| --------------------------------------------------------- | ------ |
| Kernel starts                                             | PASS   |
| Identity works                                            | PASS   |
| Memory CRUD works                                         | PASS   |
| Knowledge CRUD works                                      | PASS   |
| Conversation suite still passes                           | PASS   |
| Context coexists without writing conversation into Memory | PASS   |

---

## Known Limitations

Intentionally **not** implemented:

- LLM/automatic entity extraction from conversation
- Automatic memory extraction / promotion into World Model
- Embeddings, vector DB, semantic similarity, RAG
- Autonomous inference / confidence engine
- Planning, tool execution, approvals, learning loops
- Multi-agent systems, voice, vision, GUI
- Full temporal reasoning engine
- Automatic linking of conversation-local ephemeral context objects beyond snapshot scoping

Next natural Sandy layer after this foundation:

> **Reasoning (Initial)** — consume `ContextSnapshot` to interpret intent/situation without redesigning Context storage.

---

## Definition of Done

- [x] World entities persist
- [x] People / projects / tasks / goals / preferences / events / places / organizations work
- [x] Relationships work
- [x] Entity and relationship validation work
- [x] Status handling works
- [x] Temporal metadata works
- [x] Basic provenance works
- [x] CurrentSituation works
- [x] ContextSnapshot works
- [x] Context retrieval works
- [x] Context is deterministic
- [x] Context does not fabricate information
- [x] Conversation isolation preserved
- [x] World Model + relationships persist across process restart
- [x] Context reconstructable after restart
- [x] Identity / Memory / Knowledge / Conversation regressions pass
- [x] Kernel launch still works
- [x] Full test suite passes
- [x] Final report generated and accurate

---

## Files Added / Updated

| File                                     | Why                                                                  |
| ---------------------------------------- | -------------------------------------------------------------------- |
| `src/sandy/world.py`                     | **Added** — WorldEntity/Relationship models + WorldStore persistence |
| `src/sandy/context.py`                   | **Added** — CurrentSituation, ContextSnapshot, ContextService        |
| `src/sandy/kernel.py`                    | **Updated** — wire ContextService into kernel/create_kernel/start    |
| `src/sandy/config.py`                    | **Updated** — `recent_events_limit`                                  |
| `tests/conftest.py`                      | **Updated** — world/context fixtures                                 |
| `tests/test_regression.py`               | **Updated** — context coexistence + kernel asserts                   |
| `tests/test_world_entities.py`           | **Added** — entity CRUD/validation                                   |
| `tests/test_world_relationships.py`      | **Added** — relationship integrity/cascade                           |
| `tests/test_world_status.py`             | **Added** — active/archived filters                                  |
| `tests/test_world_temporal.py`           | **Added** — timestamps/ordering/recent events                        |
| `tests/test_world_provenance.py`         | **Added** — source validation/preservation                           |
| `tests/test_current_situation.py`        | **Added** — situation derivation/overrides                           |
| `tests/test_context_snapshot.py`         | **Added** — snapshot contents/serialization/isolation                |
| `tests/test_context_isolation.py`        | **Added** — project/conversation/relationship isolation              |
| `tests/test_context_no_hallucination.py` | **Added** — empty-world non-fabrication                              |
| `tests/test_context_e2e.py`              | **Added** — realistic end-to-end world fixture                       |
| `tests/test_context_persistence.py`      | **Added** — mandatory two-process restart                            |
| `docs/CONTEXT_WORLD_MODEL_REPORT.md`     | **Added** — this report                                              |

No Conversation/Memory/Knowledge redesign. Additive layer only.

---

## Final Assessment

```text
Context & World Model — Initial: COMPLETE
```

The layer is a persistent, testable, deterministic Phase 1 foundation for later Reasoning, Planning, Decision, Agency, and Learning systems to consume via `ContextSnapshot`.
