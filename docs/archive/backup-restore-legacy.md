# Backup / Export / Restore

> Historical procedure, superseded by the Gate 3 runbook. Its live-replacement
> and normal-startup verification guidance does not apply to current acceptance.
> Use [current operations](../operations/README.md).

## Scope

Single-machine SQLite persistence via `PersistenceService`.

Secrets (API keys, bearer tokens) are **not** stored in backup packages.
They remain in environment / configuration outside the database.

## Operations

### Create backup

```python
result = kernel.persistence.create_backup(
    destination,
    actor_principal_id="system-primary",
)
```

Requires Security authorization for export/backup on `database`.

Validated backups include integrity check + schema compatibility.

### Validate

```python
kernel.persistence.validate_backup(backup_path)
```

### Restore (safe default)

Default restores to an **alternate** database path (live DB untouched):

```python
kernel.persistence.restore_backup(
    backup_path,
    target_database=alternate_path,
    actor_principal_id="system-primary",
)
```

`replace_live=True` creates a safety backup first; failed restore preserves prior live DB.

### Export

Authorized export package (system principal). User cannot export without grant.

## Continuity expectations

A validated restore reloads durable state including (where present):

- identity
- conversations / conversation state
- memory
- knowledge
- goals
- personality
- learning experiences/signals/candidates
- actions / approvals / outcomes

After restore, start Sandy against the restored database path.

## Runtime capability note

Built-in Agency test/system capabilities re-register on initialize.
Custom runtime executors registered only in-process must be re-registered after
restart/restore (Phase 2 documented limitation).

## Tests

- `tests/persistence/test_persistence.py`
- `tests/unit/test_phase2_final_closure_stage9.py::test_s9_backup_restore_multi_entity_continuity`
