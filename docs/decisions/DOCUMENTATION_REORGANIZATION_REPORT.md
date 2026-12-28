# Documentation reorganization report

Reviewed: 2026-10-09. Scope: documentation and local documentation tooling only.

## Result

Documents are separated into architecture, requirements, roadmap, lifecycle-grouped
phase packages, operational gates, release scope, decisions, security, and archive.
The [project atlas](../portal/index.html) provides an overview, phase board,
dependency graph, architecture flows, and searchable document reader. It uses
local assets without external services or a build dependency installation.

The [status register](../roadmap/STATUS.md) distinguishes completed Phases 1–3,
partial Phases 4–5, locally accepted Phase 6, and planned Phase 6A and Phases 7–14.
These are documentation-based classifications, not a new runtime acceptance audit.
No completion percentage or production permission is inferred.

## Preservation and corrections

- Historical evidence was archived or moved, not discarded merely for being short.
- Original Phase 1 and Phase 3 package introductions remain as BUILD_PACKAGE_README.md.
- The obsolete backup/restore guide is archived; current operations link to Gate 3.
- The migration register records old and new paths for independent review.
- Phase 14 was added to master roadmap navigation; missing-reference and sequencing
  ambiguities are disclosed in the dependency notes.
- Generated navigation uses one reviewed phase-status source, phases.json.
- No exact duplicate Markdown or small.md scratch file was identified for deletion.

## Verification

Run from the repository root:

```bash
python3 tools/docs/build_portal.py
python3 tools/docs/build_portal.py --check
node --check docs/portal/app.js
git diff --check
```

Browser checks exercised overview, phase cards, acceptance-document reading,
dependency graph, full-text search, architecture flows, and a 390-pixel mobile
viewport. The migration destinations and relative Markdown links were checked.
Runtime source, application tests, and configuration were not changed. Full Sandy
regression was not rerun for this documentation-only change.

## Remaining decisions

Phase 5 closure/release reconciliation, release configuration, distributed-phase
sequencing, and consent-phase ownership remain explicit decisions. This cleanup
does not satisfy deferred hardware tests or disable excluded runtime capabilities.
See [dependency notes](../roadmap/DEPENDENCIES.md). Historical acceptance counts
retain their original scope and timestamps.
