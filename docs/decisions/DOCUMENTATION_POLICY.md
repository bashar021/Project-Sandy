# Sandy Documentation Policy

## Canonical naming

New documents use uppercase role names in phase folders:

`OVERVIEW.MD`, `ROADMAP.MD`, `PLAN.MD`, `ARCHITECTURE.MD`, `TECH_DESIGN.MD`,
`ACCEPTANCE.MD`, `EXIT.MD`, and descriptive evidence names.

Existing lowercase files are retained when they are historical acceptance
contracts or are referenced by existing links. On macOS, lowercase and
uppercase acceptance paths may resolve to the same inode; they are not separate
documents and must not be copied or edited as duplicates.

## Current versus historical documents

- Current status belongs in `../roadmap/STATUS.md` and the phase `EXIT.MD`.
- Plans describe intended work and must not claim implementation.
- Acceptance documents define requirements and test procedure.
- Evidence documents record what actually ran and must retain timestamps,
  commands, results, limitations, and fingerprints.
- Historical audits remain preserved for traceability.
- Memory-only notes and scratch documents do not belong in `docs/`.

Current phase summaries are maintained in `docs/roadmap/phases.json` and
rendered into phase READMEs, the status board and portal. Edit the source once,
then rebuild with `python3 tools/docs/build_portal.py`. Detailed acceptance
records remain the authority for scope and owner decisions.

## Duplicate-removal rule

Delete only when one of these is proven:

- exact content duplicate with no unique evidence;
- generated OS metadata such as `.DS_Store`;
- explicit scratch/memory note confirmed to have no unique decision or
  evidence.

Do not delete similarly named phase documents solely because their basenames
match; their phase directories define separate ownership.
