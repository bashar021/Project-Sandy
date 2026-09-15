# Sandy Phase 1 — Capability / Multi-Agent / Learning — Basic Report

## Executive Summary

| Item                    | Result                                          |
| ----------------------- | ----------------------------------------------- |
| Layer                   | **Capability / Multi-Agent / Learning — Basic** |
| Baseline before changes | 196 passed                                      |
| Final test count        | 217                                             |
| Passed                  | 217                                             |
| Failed                  | 0                                               |
| Kernel launch           | PASS                                            |
| Two-process restart     | PASS                                            |
| SQLite integrity        | PASS                                            |
| Assessment              | **COMPLETE** for Phase 1 basic scope            |

This layer extends Layer #10’s capability registry with discovery/metadata/requirements, adds bounded agent workers that cannot bypass Agency, and records Experiences / LearningSignals without autonomous self-modification.

### Final verification

```bash
.venv/bin/python -m pytest tests -q
# 217 passed

.venv/bin/python -m src.sandy.kernel
# Sandy is starting...
```

---

## Capability

Reuses Layer #10 `capabilities` table (no parallel registry).

Extensions:

- Metadata: `input_schema`, `output_schema`, `preconditions`, `limitations`, `supported_operations`, `version`, `provider`, `health_status`
- Table: `capability_requirements`
- Discovery APIs on `AgencyService`: `list_available_capabilities`, `find_capability`, `inspect_capability`, `check_capability_available`
- Health statuses: `available | disabled | unavailable | degraded | unknown` (never claims “healthy” without evidence)
- Discovery never scans host executables

Relationship with Agency unchanged:

```text
Capability → Agency permission → Approval → Executor → Outcome
```

---

## Multi-Agent

Module: `src/sandy/agents.py`

- `AgentDefinition` with explicit `allowed_capability_ids`
- `AgentTask` / `AgentTaskResult`
- Delegation depth + iteration hard caps
- `run_agent_task()` is explicit; creation does not execute
- Capability use goes through Agency; agents cannot self-approve high-risk actions
- Agents cannot spawn agents or modify permissions

---

## Learning

Module: `src/sandy/learning.py`

- `Experience` + `LearningSignal` with provenance, strength, confidence
- Lifecycle: `observed → reviewed → accepted|rejected → applied`
- Helpers for action outcomes, corrections, prediction/decision feedback
- `apply_signal()` only after accept; Phase 1 memory apply via `MemoryStore`
- Creating signals never mutates personality/goals/values/permissions/capabilities

---

## Architecture

```text
Capability
    ↓
Agency
    ↓
Action
    ↓
Outcome
    ↓
Experience
    ↓
Learning Signal
    ↓
Explicit Application
```

```text
Agent
    ↓
Bounded Task
    ↓
Agency (only execution path)
```

Kernel exposes: `capabilities`, `capability_store`, `agents`, `agent_store`, `learning`, `experience_store`, `learning_store`.

---

## Context Integration

Additive fields:

- `active_agents`
- `active_agent_tasks`
- `recent_experiences`
- `pending_learning_signals`
- `recent_learning_signals`

Context never runs agents or applies learning.

---

## Security Boundaries

- No autonomous swarm / agent spawning / unlimited recursion
- No permission escalation / approval bypass
- No learning self-modification
- No hidden chain-of-thought
- No unrestricted execution
- No automatic capability enabling
- No automatic goal/value/motivation/personality generation

---

## Testing

| Item     | Result     |
| -------- | ---------- |
| Baseline | 196 passed |
| Final    | 217 passed |
| Failed   | 0          |
| Restart  | PASS       |
| Kernel   | PASS       |

Added:

- `tests/test_capability_discovery.py`
- `tests/test_agents.py`
- `tests/test_learning.py`

---

## Known Limitations

Deferred:

- advanced multi-agent orchestration / autonomous loops
- agent spawning / distributed agents / cloud workers
- model training / RL / fine-tuning / embeddings / vector search
- autonomous self-modification / permission changes / goal generation
- advanced capability discovery / external capability installation
- apply targets beyond memory (`knowledge`, preferences, capability metadata)

---

## Files

**Added:** `src/sandy/agents.py`, `src/sandy/learning.py`, capability/agent/learning tests, this report

**Modified:** `src/sandy/agency.py` (capability metadata/discovery), `config.py`, `context.py`, `kernel.py`, `tests/conftest.py`

**Tables added/extended:** `capability_requirements`; capability metadata columns; `agent_definitions`, `agent_tasks`, `agent_task_results`, `experiences`, `learning_signals`

---

## Definition of Done

Capability, Multi-Agent, Learning, Integration, Safety, Persistence, and Verification checklist items verified against the implementation and test suite.

**Final assessment: COMPLETE**
