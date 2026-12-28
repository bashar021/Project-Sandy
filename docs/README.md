# Project Sandy Documentation Hub

Open the [interactive Project Atlas](portal/index.html) for the phase board,
dependency graph, architecture flows and searchable document reader. It works
locally without installing packages or starting Sandy.

This directory is the documentation source of truth for Sandy's architecture,
requirements, implementation phases, acceptance evidence, operations, and
future evolution.

## Start here

1. [Phase status](roadmap/STATUS.md) — what is complete, partial, planned, or
   deferred.
2. [First production release scope](releases/first-local-release/SCOPE.MD) — what
   the first release includes and explicitly excludes.
3. [Architecture index](architecture/README.md) — how to understand Sandy's
   technical design.
4. [Requirements index](requirements/README.md) — feature source, traceability,
   and future capability ownership.
5. [Agent TODO register](roadmap/DEFERRED_WORK.md) — deferred work that must not be
   silently treated as complete.

## Documentation areas

| Area | Location | Purpose |
|---|---|---|
| Architecture | [`architecture/`](architecture/) | System-wide architecture and repository structure. |
| Requirements | [`requirements/`](requirements/README.md) | Original feature catalogue and evolving requirements. |
| Roadmap | [`roadmap/`](roadmap/STATUS.md) | Status, dependencies, deferred work and master plan. |
| Phase execution | [`phases/`](phases/) | Phase plans, technical design, implementation handoffs, acceptance, and exit evidence. |
| Operations | [`operations/`](operations/) | Backup, restore, deployment, and operational procedures. |
| Security | [`security/`](security/) | Security audits and trust-boundary evidence. |
| Decisions | [`decisions/`](decisions/) | Architectural and product decisions. |
| Releases | [`releases/`](releases/first-local-release/SCOPE.MD) | Release scope and exclusions. |
| Archive | [`archive/`](archive/README.md) | Historical evidence and path migration map. |

## Physical layout

```text
docs/
  portal/                    Offline visual navigation
  requirements/
    catalogue/               Original features and capability map
    evolution/               New device/voice requirements
  architecture/              Shared architecture reference
  roadmap/                   Status, dependencies, master roadmap, backlog
  phases/
    completed/               Phases 1, 2, 3
    partial/                 Phases 4, 5
    accepted-local/          Phase 6, bounded local acceptance
    planned/                 Phase 6A, Phases 7–14
  operations/stage-f/         Gates 1–5, each in its own folder
  releases/                  Release scope
  decisions/                 Architecture and owner decision navigation
  security/                  Security audits
  archive/                   Historical reports
```

For development, open your phase README, read its plan and design, then follow
acceptance. For operations, use [the operations index](operations/README.md).
Full plans and evidence are retained; summaries are navigation aids.

Rebuild after documentation edits:

```bash
python3 tools/docs/build_portal.py
python3 tools/docs/build_portal.py --check
```

## Phase document convention

Each phase roadmap should use these roles where applicable:

- `OVERVIEW.MD` — purpose, scope, dependencies, and current status;
- `ROADMAP.MD` or `PLAN.MD` — ordered implementation work;
- `ARCHITECTURE.MD` — ownership and boundaries;
- `TECH_DESIGN.MD` — contracts and implementation details;
- `ACCEPTANCE.MD` — executable acceptance contract;
- `EXIT.MD` — final status, limitations, and sign-off fields;
- `*_EVIDENCE.MD` — immutable historical execution evidence.

Historical reports remain in place and are not substitutes for the current
phase status documents.

## Status vocabulary

Use only these technical states unless a document is explicitly historical:

`COMPLETE`, `CONDITIONALLY_CLOSED`, `PARTIAL`, `PLANNED`, `DEFERRED`,
`NOT_TESTED`, `EXTERNALLY_DEFERRED`, `BLOCKED`.

Owner approval and production authorization are separate fields and must never
be inferred from a technical PASS.
