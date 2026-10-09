# Historical evidence archive

These documents retain prior implementation reviews and decisions. They are
kept because their commands, findings and limitations are unique evidence.
They do not override [current phase status](../roadmap/STATUS.md).

- `foundation-reports/`: original Phase 1 component/closure reports.
- `cross-phase-reviews/`: earlier multi-phase audits and chat trails.
- `DOCUMENT_MIGRATION.json`: exact old/new path mapping and pre-migration text
  hashes, including existing navigation documents.

No exact-content duplicate Markdown file was found in the earlier inventory.
The repeated names ACCEPTANCE/ARCHITECTURE in different phases are distinct
contracts. No `small.md` file was found; short decision/exit records are kept.

This migration preserves full document bodies, except reference corrections
and explicitly identified status/navigation updates. Git retains the original
tracked paths and text for recovery. Current indexes are rebuilt from
`roadmap/phases.json`; use `python3 tools/docs/build_portal.py` after changes.
