# Execution order and unresolved scope

Phase numbers identify capability packages. They do not prove completion or
require every optional package to ship in the first release.

## First release

Phases 1–3 are recorded closed. Phase 4 remains partial. Phase 5 is conditionally
closed in the repository documents. Phase 6 and Stage F have bounded local
acceptance. The typed/local first-release scope excludes native sensors,
remote devices, external email/calendar actions and background voice.

Before release, reconcile the remaining Phase 5 acceptance record against the
selected release scope, choose a deployment configuration, and prove excluded
capabilities cannot execute through that configuration. Previously successful
screen capture does not mean it has been disabled by the scope document.

## Shared consent: Phase 6A, 13 and 14

Phase 14 owns guided OS consent and stable application identity. Phase 6A owns
local microphone capture and voice interaction. Phase 13 owns authenticated
remote routing and target-local enforcement. Schedule the relevant shared
Phase 14 consent work before accepting a guided permission experience in 6A
or 13. Reuse existing permission policies and sessions; do not implement three
independent consent systems. These are future packages, excluded from release 1.

## Distributed scope: Phase 12 and 13

The Phase 13 roadmap describes placement after Phase 12, while Phase 12 and
the cross-phase traceability include distributed continuity. This is an
unresolved scheduling/scope dependency in the source plans. Phase 12 can only
claim distributed behavior after Phase 13 evidence exists. Before implementing
that portion, explicitly schedule the Phase 13 prerequisite or split Phase 12
local and distributed acceptance. The dashboard shows core reuse edges and
does not assert this scheduling question is already resolved.

## External adapters

Email, external calendars and other real external effects remain deferred in
[DEFERRED_WORK.md](DEFERRED_WORK.md). Their future provider/security workstream
has not been assigned a new approved numbered phase. Do not silently treat
Phase 6's local acceptance as acceptance of these adapters.

## Evidence rules

Plans are intentions. Acceptance contracts are tests to run. Evidence records
describe past executions. Owner decisions authorize or accept a particular
scope. A documentation migration does not rerun or renew any of these results.
