# Repository Architecture Migration Report

## 1. Objective

Migrate Project Sandy from a flat `src/sandy/*.py` module layout into the finalized **Domain + Platform / Modular Monolith** repository architecture—without adding capabilities, changing Phase 1 behavior, resetting the database, or starting Phase 2.

## 2. Old → New Mapping

| Old Path                            | New Path                                                                |
| ----------------------------------- | ----------------------------------------------------------------------- |
| `src/sandy/kernel.py`               | `src/sandy/core/kernel/kernel.py` (+ compat shim `src/sandy/kernel.py`) |
| `src/sandy/identity.py`             | `src/sandy/core/identity/identity.py`                                   |
| `src/sandy/config.py`               | `src/sandy/core/configuration/config.py`                                |
| `src/sandy/state.py`                | `src/sandy/infrastructure/persistence/state.py`                         |
| `src/sandy/persistence.py`          | `src/sandy/infrastructure/persistence/persistence.py`                   |
| `src/sandy/memory.py`               | `src/sandy/cognition/memory/memory.py`                                  |
| `src/sandy/knowledge.py`            | `src/sandy/cognition/knowledge/knowledge.py`                            |
| `src/sandy/context.py`              | `src/sandy/cognition/context/context.py`                                |
| `src/sandy/world.py`                | `src/sandy/cognition/context/world.py`                                  |
| `src/sandy/conversation.py`         | `src/sandy/cognition/context/conversation.py`                           |
| `src/sandy/conversation_service.py` | `src/sandy/cognition/context/conversation_service.py`                   |
| `src/sandy/reasoning.py`            | `src/sandy/cognition/reasoning/reasoning.py`                            |
| `src/sandy/planning.py`             | `src/sandy/cognition/planning/planning.py`                              |
| `src/sandy/learning.py`             | `src/sandy/cognition/learning/learning.py`                              |
| `src/sandy/goals.py`                | `src/sandy/self/goals/goals.py`                                         |
| `src/sandy/personality.py`          | `src/sandy/self/personality/personality.py`                             |
| `src/sandy/agency.py`               | `src/sandy/agency/actions/agency.py`                                    |
| `src/sandy/agents.py`               | `src/sandy/agency/agents/agents.py`                                     |
| `src/sandy/perception.py`           | `src/sandy/perception/text/perception.py`                               |
| `src/sandy/interface.py`            | `src/sandy/interfaces/cli/interaction.py`                               |
| `src/sandy/cli.py`                  | `src/sandy/interfaces/cli/cli.py` (+ compat shim `src/sandy/cli.py`)    |
| `src/sandy/security.py`             | `src/sandy/security/authorization/security.py`                          |
| `src/sandy/model.py`                | `src/sandy/providers/models/model.py`                                   |

### Placeholder / re-export packages (no behavior split)

Phase 1 monoliths were preserved. Sibling packages re-export where appropriate:

- `cognition/decision`, `cognition/prediction` → planning
- `self/values`, `self/motivation` → goals
- `self/presence`, `self/relationship` → personality
- `agency/capabilities`, `agency/approvals`, `agency/outcomes` → actions
- Empty future packages: voice/vision/sensors, web/mobile/desktop, embeddings/vector stores, messaging/networking/scheduling/distributed, shared/\*, etc.

## 3. Import Changes

- Internal package imports updated from flat `from .memory import ...` to domain paths such as `from src.sandy.cognition.memory.memory import ...` (implementation modules) or package re-exports (`from src.sandy.cognition.memory import MemoryStore`).
- Tests updated to import from the new domain packages.
- Compatibility entry points retained:

```text
python -m src.sandy.kernel
python -m src.sandy.cli
python -m src.sandy.core.kernel
python -m src.sandy.interfaces.cli
```

## 4. Test Organization

| Category             | Contents                                                                                                |
| -------------------- | ------------------------------------------------------------------------------------------------------- |
| `tests/unit/`        | Pure module/behavior tests (world, conversation store, goals model, planning units, agency units, etc.) |
| `tests/integration/` | Cross-layer / multi-service tests (corrections, learning, agents, cross-layer Phase 1, integrations)    |
| `tests/security/`    | Security + hardening                                                                                    |
| `tests/persistence/` | Restart, multi-day, persistence, schema                                                                 |
| `tests/end_to_end/`  | Regression, e2e conversation/context, interface/perception flow                                         |
| `tests/evaluation/`  | Empty (reserved)                                                                                        |
| `tests/performance/` | Empty (reserved)                                                                                        |

`tests/conftest.py` remains at `tests/` root.

Nested subprocess tests now resolve `PROJECT_ROOT` via `Path(__file__).resolve().parents[2]`.

## 5. Documentation Organization

| Destination            | Contents                                                                       |
| ---------------------- | ------------------------------------------------------------------------------ |
| `docs/architecture/`   | Architecture 14-parts, flow diagram, folder-structure, this migration report   |
| `docs/phases/`         | Phase 1 roadmap, development roadmap, cursor reports, personality report       |
| `docs/requirements/catalogue/` | features.md, capability map HTML                                               |
| `docs/decisions/`      | README pointing to Phase 1 technical decisions (historical location preserved) |
| `docs/operations/`     | Reserved                                                                       |
| `docs/research/`       | Reserved                                                                       |

Historical report content was preserved; files were moved, not rewritten.

## 6. Database Safety

| Check                      | Result                                                                                                            |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------- |
| Database path              | `data/sandy.db` (preserved)                                                                                       |
| Accidental package DB      | Removed `src/sandy/data` created by temporary mis-resolved `project_root` during migration                        |
| Schema version             | **2** (unchanged)                                                                                                 |
| `PRAGMA integrity_check`   | `ok`                                                                                                              |
| `PRAGMA foreign_key_check` | empty (pass)                                                                                                      |
| Identity                   | `sandy-primary` preserved                                                                                         |
| Config root resolution     | Updated to locate repo root via `pytest.ini` / `src`+`data` markers so depth changes cannot relocate the database |

## 7. Validation

```text
test count before: 370 passed
test count after:  370 passed
failures: 0
errors: 0

kernel launch: PASS (python -m src.sandy.kernel)
CLI: PASS (/remember, /memories, /search, exit)
restart continuity: PASS (fresh process reads same data/sandy.db)
```

## 8. Architectural Result

The repository now follows the finalized Domain + Platform / Modular Monolith layout:

```text
src/sandy/{core,cognition,self,agency,perception,interfaces,security,providers,infrastructure,shared}
tests/{unit,integration,security,persistence,end_to_end,evaluation,performance}
docs/{architecture,specifications,decisions,phases,operations,research}
data/, config/, scripts/, examples/, tools/
```

## 9. Behavior Changes

```text
None intended.
```

Compatibility-only changes:

1. Import paths moved to domain packages (behavior unchanged).
2. `SandyConfig.project_root` resolution updated so configuration depth no longer points at `src/sandy/` (required to keep `data/sandy.db` location stable).
3. Thin entry-point shims retained at `src/sandy/kernel.py` and `src/sandy/cli.py`.

## 10. Deferred Work

This migration did **not** implement Phase 2. It did not add embeddings, RAG, voice/vision, web/mobile UIs, distributed execution, OAuth/SSO, autonomous agents, or automatic memory extraction. Empty directories exist only as reserved architectural slots.
