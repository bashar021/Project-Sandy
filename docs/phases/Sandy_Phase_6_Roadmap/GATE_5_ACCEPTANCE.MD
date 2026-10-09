# Project Sandy — Gate 5 Acceptance Record

**Technical result:** `PASS` — executed repository-achievable isolated scope  
**Owner operational acceptance:** `APPROVED` — 2026-10-09  
**Production authorization:** `NOT_AUTHORIZED`  
**Gate 5 official closure:** `CLOSED` — tested local repository scope  
**Stage F local operational acceptance:** `CLOSED`

## Executed release fingerprint

Evidence root:
`/private/tmp/sandy-gate5-final-rehearsal`

| Field | Recorded value |
| --- | --- |
| Fingerprint | `gate5-8bb970abab7c9dd0dd2899d2` |
| Commit | `164b309689d103ece57875b095f86fedd32708a4` |
| Worktree | Dirty; 9 changed files at run start; digest recorded |
| Runtime | Python 3.14.7, macOS 26.5.1 arm64 |
| Schema | 6 |
| Model profile | Mock/local acceptance profile |
| External actions | False |
| Providers activated | False |
| Live DB replacement | False |

## Requirement matrix

| ID | Requirement | Evidence | Status |
| --- | --- | --- | --- |
| A-01 | Immutable release/evidence fingerprint and post-run consistency | `fingerprint.json`; `post_run_consistency.consistent=true` | `PASS` |
| A-02 | Read-only doctor and isolated configuration | `evidence/doctor-before-init.json`; runner test | `PASS` |
| A-03 | Startup, readiness, and shutdown | `evidence/startup-health.json`; kernel lifecycle | `PASS` |
| A-04 | Ownership and crash reacquisition | Gate 4 harness `crash_release=PASS` | `PASS` |
| A-05 | Essential failure boundary | Existing Security/persistence regression coverage | `PASS` |
| B-01 | Bounded passive probe | `evidence/health-observation.json` | `PASS` |
| B-02 | Health/monitoring/privacy behavior | Gate 2 tests; focused result 39 passed | `PASS` |
| B-03 | Sanitized diagnostic payloads | Gate 2 hostile-input tests | `PASS` |
| B-04 | Freshness/provenance | Gate 2 freshness tests | `PASS` |
| C-01 | Backup creation and validation | `evidence/backup-result.json` | `PASS` |
| C-02 | Side-effect-free alternate verification | `evidence/alternate-verification.json` | `PASS` |
| C-03 | Gate 4 restart/Agency recovery | Gate 4 suite and 100-cycle harness | `PASS` |
| C-04 | UNKNOWN/no-replay behavior | Gate 4 Agency crash assertions | `PASS` |
| C-05 | Calendar identity/duplicate prevention | Gate 4 calendar subprocess test | `PASS` |
| D-01 | Reproducible operator runbook rehearsal | `evidence/runbook-rehearsal.json`; all required steps PASS from a fresh root | `PASS` |
| D-02 | Consolidated owner review | Owner approval recorded below on 2026-10-09 | `PASS` |
| X-01 | Phase 4 native providers | Existing deferred register | `EXTERNALLY_DEFERRED` |
| X-02 | Windows-native validation | No Windows host evidence | `EXTERNALLY_DEFERRED` |
| X-03 | Physical power-loss behavior | Not performed | `NOT_TESTED` |
| X-04 | Production authorization | Explicitly excluded | `NOT_TESTED` |

## Exact executed results

```text
Gate 5 runner: PASS
Focused Gate 2 + Gate 4 checks: 39 passed in 16.80s
Gate 4 restart harness: PASS; cycles=100; elapsed_seconds=29.624;
  runtime_rows=102; recovery_decision_rows=0; crash_release=PASS;
  open_file_descriptors_after_run=238; external_actions=false;
  providers_activated=false
Full regression: 1099 passed, 8 skipped in 166.33s
git diff --check: PASS
```

Skipped tests remain external/deferred:

- four Phase 4 live-provider tests requiring `SANDY_LIVE_ACCEPTANCE=1`;
- four optional live model/provider tests requiring
  `SANDY_LIVE_MODEL_TESTS=1` (Gemini also requires `GEMINI_API_KEY`).

## Decision fields

| Decision | Result | Owner | Date | Evidence |
| --- | --- | --- | --- | --- |
| Gate 5 technical acceptance | PASS — repository-achievable isolated scope | | 2026-10-09 | fingerprint and evidence root |
| Gate 5 owner operational acceptance | APPROVED | Owner | 2026-10-09 | Explicit owner decision; bounded local scope |
| Production authorization | NOT_AUTHORIZED | | | Separate explicit authorization required |
