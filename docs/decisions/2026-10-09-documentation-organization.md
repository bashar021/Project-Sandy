# Documentation organization decision

Date: 2026-10-09. Authorization: owner requested document reorganization,
clear phase separation and visual navigation. Scope: documentation and tooling.

## Structure

Requirements, architecture, roadmap, phase execution, operations, release scope,
decisions and historical evidence have distinct directories. Phases are grouped
by recorded lifecycle: completed, partial, accepted-local and planned. Accepted
local scope is separated from full product completion.

## Sources of truth

- `roadmap/phases.json`: reviewed phase summary and evidence links.
- `roadmap/STATUS.md` and each phase README: generated navigation.
- Each phase/gate acceptance and owner record: detailed historical authority.
- `requirements/catalogue/features.md`: unchanged product feature inventory.
- `releases/first-local-release/SCOPE.MD`: release inclusion/exclusion decision.
- Portal catalogue: generated read-only view, never a separate status authority.

The portal uses local static assets and embedded document text. It does not
start Sandy, contact providers or send user content to a service. Document
content is rendered as text and safe Markdown elements; raw HTML is not executed.

## Verification and maintenance

Run `python3 tools/docs/build_portal.py --check` to check generated navigation,
evidence targets and relative Markdown links. Rebuild without `--check` after
editing documents. Open `docs/portal/index.html` directly; no hosted deployment
is necessary. Source links open original Markdown files.

Paths changed; old conversation bookmarks may need the migration map. Do not
create a second copy at each old path. This audit does not claim new runtime
test results or change owner acceptance. Original documents remain in Git.
