# Sandy Phase 1 — Conversation Layer Report

## Executive Summary

| Item                  | Result                                  |
| --------------------- | --------------------------------------- |
| Implementation status | Complete for Phase 1 conversation scope |
| Overall result        | PASS                                    |
| Test count            | 27                                      |
| Passed                | 27                                      |
| Failed                | 0                                       |
| Assessment            | **COMPLETE**                            |

The Conversation layer turns Sandy from a persistent runtime with Identity, Memory, and Knowledge into a persistent conversational assistant with:

- SQLite-backed conversation sessions and messages
- Short-term context derived from recent conversation history
- A provider-independent `ModelInterface`
- A deterministic `MockModel` for offline testing
- Kernel-integrated `ConversationService` orchestration

Conversation history remains separate from durable Memory.

### Known limitations (intentionally deferred)

- No semantic memory retrieval / automatic memory extraction
- No vector embeddings / RAG
- No full Context & World Model or advanced reasoning
- No planning, tools, agency, approvals, or outcome learning
- No personality engine, multi-agent system, voice, vision, or GUI
- Default runtime model is `MockModel` (real providers plug in later via `ModelInterface`)

---

## Architecture Implemented

### Conversation model

`Conversation` (`src/sandy/conversation.py`):

- `conversation_id`
- `created_at`
- `updated_at`
- `status` (`active` | `archived`)

### Message model

`ConversationMessage`:

- `message_id`
- `conversation_id`
- `role` (`user` | `assistant` | `system`)
- `content`
- `created_at`
- `sequence` (explicit per-conversation ordering)

### ConversationStore

Persistence-only store over existing `SandyState` / SQLite:

- `create_conversation`, `get_conversation`, `list_conversations`
- `update_conversation`, `archive_conversation`, `delete_conversation`
- `add_message`, `get_message`, `get_messages`, `get_recent_messages`

Does **not** call a model and does **not** decide assistant text.

### Short-term context

Derived from recent messages only:

- Configurable via `SandyConfig.conversation_context_window` (default `20`)
- `ConversationService.build_short_term_context()` uses `get_recent_messages`
- No semantic retrieval

### ModelInterface

Provider-independent protocol in `src/sandy/model.py`:

```text
ConversationService → ModelInterface → MockModel / future provider
```

`ModelMessage(role, content)` is the transport shape.

### Mock model

`MockModel.generate(...)` returns:

```text
Mock response: <last user content>
```

Also includes `FailingModel` for failure-path tests.

### ConversationService

`src/sandy/conversation_service.py` orchestrates:

1. Validate input
2. Persist user message
3. Load recent history / short-term context
4. Call `ModelInterface.generate`
5. Persist assistant message
6. Return observable `ConversationTurnResult`

**Model failure policy:** user message remains recorded; no assistant message is stored; exception propagates.

**Empty input policy:** `""` / whitespace rejected with `ConversationError`; nothing written.

### Kernel integration

`SandyKernel` now coordinates:

- Identity
- Memory
- Knowledge
- Conversation (`ConversationService`)

Factory: `create_kernel(config=None, model=None)`.

Launch remains:

```bash
python -m src.sandy.kernel
```

---

## Database Changes

Through existing `SandyState` (single SQLite DB). Foreign keys enabled per connection.

### New tables

**conversations**

| Column          | Type             |
| --------------- | ---------------- |
| conversation_id | TEXT PRIMARY KEY |
| created_at      | TEXT NOT NULL    |
| updated_at      | TEXT NOT NULL    |
| status          | TEXT NOT NULL    |

**conversation_messages**

| Column                            | Type                                                  |
| --------------------------------- | ----------------------------------------------------- |
| message_id                        | TEXT PRIMARY KEY                                      |
| conversation_id                   | TEXT NOT NULL (FK → conversations, ON DELETE CASCADE) |
| role                              | TEXT NOT NULL                                         |
| content                           | TEXT NOT NULL                                         |
| created_at                        | TEXT NOT NULL                                         |
| sequence                          | INTEGER NOT NULL                                      |
| UNIQUE(conversation_id, sequence) |                                                       |

### Indexes

- `idx_conversation_messages_conv_seq` on `(conversation_id, sequence)`

### Migrations

None. Tables are created with `CREATE TABLE IF NOT EXISTS` during store initialization.

### Related fix

`knowledge` table DDL now includes the `content` column so Knowledge CRUD matches the existing insert/select paths (required for regression).

---

## Tests Performed

Command:

```bash
.venv/bin/python -m pytest tests -v
```

Result: **27 passed** in ~0.26s

| Test name                                                      | Purpose                                      | Command / method    | Expected                                                  | Actual              | Result |
| -------------------------------------------------------------- | -------------------------------------------- | ------------------- | --------------------------------------------------------- | ------------------- | ------ |
| `test_short_term_context_window`                               | Recent-message window + ordering + isolation | pytest              | Last 3 messages only, correct order, correct conversation | Last 3 (`m3,m4,m5`) | PASS   |
| `test_conversation_isolation`                                  | A/B conversation isolation                   | pytest              | A never returns B messages                                | Isolated            | PASS   |
| `test_message_ordering_is_deterministic`                       | Explicit sequence ordering                   | pytest              | 1→2→3→4                                                   | Exact order         | PASS   |
| `test_conversation_survives_process_restart`                   | Two-process continuity                       | pytest + subprocess | History survives restart; new turn appends                | 2 then 4 messages   | PASS   |
| `test_mock_model_is_deterministic`                             | Mock model contract                          | pytest              | `Mock response: Hello Sandy`                              | Match               | PASS   |
| `test_send_message_updates_conversation_timestamp`             | updated_at touch                             | pytest              | Timestamp advances                                        | Advanced            | PASS   |
| `test_conversation_not_written_into_memory`                    | History ≠ Memory                             | pytest              | Message not in MemoryStore                                | Separate            | PASS   |
| `test_invalid_context_limit`                                   | Invalid window rejected                      | pytest              | Error on limit < 1                                        | Error               | PASS   |
| `test_create_conversation_has_stable_id_and_timestamps`        | Session create                               | pytest              | Stable id + timestamps                                    | Present             | PASS   |
| `test_create_conversation_with_explicit_id`                    | Explicit conversation id                     | pytest              | Uses provided id                                          | Match               | PASS   |
| `test_duplicate_conversation_id_rejected`                      | Duplicate ID integrity                       | pytest              | Clean rejection                                           | Rejected            | PASS   |
| `test_add_and_get_messages_with_roles_and_order`               | Roles + order + timestamps                   | pytest              | user/assistant alternating                                | Match               | PASS   |
| `test_get_message_by_id`                                       | Message fetch                                | pytest              | Round-trip                                                | Match               | PASS   |
| `test_unknown_conversation_fails_cleanly`                      | Unknown ID handling                          | pytest              | `ConversationNotFoundError`                               | Raised              | PASS   |
| `test_list_conversations`                                      | List + status filter                         | pytest              | Active/archived listing                                   | Correct             | PASS   |
| `test_archive_and_delete_do_not_corrupt_other_conversations`   | Delete isolation                             | pytest              | Other conversation intact                                 | Intact              | PASS   |
| `test_duplicate_message_id_rejected`                           | Duplicate message IDs                        | pytest              | Clean rejection                                           | Rejected            | PASS   |
| `test_invalid_role_rejected`                                   | Role validation                              | pytest              | Invalid role rejected                                     | Rejected            | PASS   |
| `test_end_to_end_conversation_with_mock_model`                 | Full turn loop                               | pytest              | 4 persisted messages                                      | user/assistant ×2   | PASS   |
| `test_empty_messages_rejected`                                 | Empty/whitespace validation                  | pytest              | No DB writes                                              | Empty history       | PASS   |
| `test_model_failure_keeps_user_message_and_no_assistant_reply` | Model failure policy                         | pytest              | User kept; no assistant; error raised                     | Match               | PASS   |
| `test_identity_memory_knowledge_and_conversation_coexist`      | Kernel wiring + separation                   | pytest              | All subsystems work together                              | Pass                | PASS   |
| `test_state_persistence_across_reload`                         | Identity persistence                         | pytest              | Same identity after reload                                | Same                | PASS   |
| `test_memory_crud`                                             | Memory regression                            | pytest              | CRUD works                                                | Pass                | PASS   |
| `test_knowledge_crud`                                          | Knowledge regression                         | pytest              | CRUD works                                                | Pass                | PASS   |
| `test_kernel_module_launch_still_works`                        | Kernel factory start                         | pytest + subprocess | Starts with conversation                                  | Pass                | PASS   |
| `test_python_module_entry_point`                               | `python -m src.sandy.kernel`                 | pytest + subprocess | Starts                                                    | Pass                | PASS   |

---

## Persistence Test

**Test:** `test_conversation_survives_process_restart`

**Process 1**

- Create conversation `restart-conversation`
- Send: `My name is Bashar.`
- Persist mock assistant response
- Exit process

**Process 2**

- Reload same SQLite data directory
- Retrieve history (must contain both messages)
- Send: `What is my name?`
- Persist second assistant response

**Result:** PASS — final history has 4 messages across both processes.

---

## Isolation Test

**Test:** `test_conversation_isolation`

- Conversation A: `A-specific message`
- Conversation B: `B-specific message`

Retrieving A never returns B; retrieving B never returns A.

**Result:** PASS

---

## Context Test

**Test:** `test_short_term_context_window`

With `conversation_context_window=3` and five stored messages, recent context returns only the last three in ascending sequence order, scoped to the selected conversation.

**Result:** PASS

---

## Model Failure Test

**Test:** `test_model_failure_keeps_user_message_and_no_assistant_reply`

Policy:

1. Persist user message first
2. Call model
3. On failure: raise error, do not store assistant message

**Result:** PASS — one user message remains; no assistant message; `RuntimeError` observable.

---

## Existing System Regression

| Check                                             | Result |
| ------------------------------------------------- | ------ |
| Kernel starts (`python -m src.sandy.kernel`)      | PASS   |
| Identity persists                                 | PASS   |
| Memory CRUD works                                 | PASS   |
| Knowledge CRUD works                              | PASS   |
| Conversation coexists without writing into Memory | PASS   |

---

## Phase 1 Conversation Completion Assessment

**COMPLETE**

Definition-of-done checklist:

- [x] Conversation sessions persist
- [x] Conversation messages persist
- [x] User/assistant roles work
- [x] Message ordering is deterministic
- [x] Multiple conversations are isolated
- [x] Recent-message short-term context works
- [x] Model abstraction exists
- [x] Deterministic mock model exists
- [x] ConversationService orchestrates the conversation
- [x] User messages are saved
- [x] Assistant responses are saved
- [x] Model failures are handled cleanly
- [x] Empty messages are rejected
- [x] Conversation survives a process restart
- [x] Existing Sandy functionality still works
- [x] Comprehensive tests pass
- [x] This report exists and matches actual results

---

## Files Added / Updated

| Path                                | Role                                      |
| ----------------------------------- | ----------------------------------------- |
| `src/sandy/conversation.py`         | Models + ConversationStore                |
| `src/sandy/conversation_service.py` | Orchestration                             |
| `src/sandy/model.py`                | ModelInterface / MockModel / FailingModel |
| `src/sandy/kernel.py`               | Kernel wiring + `create_kernel`           |
| `src/sandy/config.py`               | `conversation_context_window`             |
| `src/sandy/state.py`                | Foreign-key-aware connections             |
| `src/sandy/knowledge.py`            | Schema fix (`content` column)             |
| `tests/*`                           | Conversation + regression suite           |
| `pytest.ini`                        | Test discovery / pythonpath               |
| `docs/CONVERSATION_LAYER_REPORT.md` | This report                               |
