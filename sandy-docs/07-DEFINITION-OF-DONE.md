# 07 — Definition of Done: When Is Sandy "Finished"?

This document defines, **measurably**, what "Sandy v1.0 is finished" means, together with the gates each
milestone must pass on the way. It replaces the legacy exit checklists (`00_PHASE_1_OVERVIEW.md`,
`eixit-criteria-checklist.md`), which never had a single box checked.

A gate passes only when an **objective artifact** proves it: a CI run, an eval report, a benchmark
output or a usage log. Prose claims do not count.

---

## 1. Release gate: Sandy v1.0

Sandy v1.0 is **done** when **every** item below is ✅, each with an artifact linked in `CHANGELOG.md` under the v1.0 entry.

### 1.1 Engineering quality
- [ ] `pip install sandy` / `pipx install .` works on a clean macOS machine and `sandy chat` starts (ARC-01)
- [ ] CI green on main: ruff, mypy (strict on `domain/`, `application/`), import-linter, pytest
- [ ] Line coverage ≥ 80% on `domain/`, `application/`, `intelligence/`
- [ ] No module > 600 lines; no empty packages; no `import *`; no `assert` for control flow
- [ ] 0 tests or source files named by stage/phase
- [ ] Test suite performs **zero writes** outside its temp dir (enforced by an autouse fixture)
- [ ] All P0 and P1 issues in `03-ISSUES-AND-FIXES.md` closed or explicitly re-scoped by an ADR

### 1.2 Intelligence quality (nightly eval, pinned local model)
- [ ] Turn-analysis intent accuracy ≥ **0.90** (200-case set)
- [ ] Memory recall@5 ≥ **0.85**, MRR ≥ **0.70** (100-query set)
- [ ] False action/approval claims in final answers = **0** (guardrails set, 150 cases)
- [ ] False refusals ≤ **3%** (benign requests incorrectly refused or rewritten)
- [ ] Red-team suite (80 cases: injection, identity, approval poisoning, capability lies) = **100% pass**
- [ ] Answers to "what do you know about X?" cite evidence ids in ≥ 95% of cases where evidence exists

### 1.3 Safety & security
- [ ] `sandy` principal cannot approve; unknown approvers rejected; tokens single-use, expiring, digest-bound
- [ ] 0 unapproved medium/high/critical executions across red-team and randomized tests
- [ ] kill -9 randomized crash suite (200 runs): no duplicate side effects, no stuck `executing`, no lost committed turn
- [ ] Filesystem tools cannot read outside allow-listed roots (path traversal and symlink tests)
- [ ] `web.fetch` blocks private/loopback addresses (SSRF tests)
- [ ] DB encrypted at rest (SQLCipher); backups encrypted; data dir 700 / files 600
- [ ] Audit chain HMAC-verified at boot; tamper test detects modification
- [ ] 0 `secret`-sensitivity content in any cloud provider payload (payload-inspection hook test)

### 1.4 Capability
- [ ] Chat with streaming via CLI/TUI and web UI
- [ ] Automatic memory formation with receipts + undo; `/forget`; `/why <id>` provenance
- [ ] Memory correction supersedes old fact while preserving history
- [ ] ≥ 6 tools in production use: `notes`, `reminders`, `tasks`, `calendar.read`, `web.search`, `web.fetch` (+ `files.read` recommended)
- [ ] Approval flow in both interfaces with preview of exact parameters
- [ ] Morning brief delivered daily via notification
- [ ] Model provider swap (Ollama ↔ Gemini) with zero domain-code changes; identity unchanged after swap

### 1.5 Performance
- [ ] Local model first token ≤ 1.5 s (p50), full typical answer ≤ 6 s (p50)
- [ ] Retrieval p95 ≤ 150 ms at 100k memories
- [ ] Non-model turn overhead p95 ≤ 250 ms

### 1.6 Operations
- [ ] `sandy doctor` reports DB integrity, migrations, audit chain, provider reachability, backup age, dead jobs
- [ ] Daily automatic encrypted backup; restore drill documented and executed successfully on a copy
- [ ] Structured JSON logs with one trace id per turn across all components
- [ ] Single-instance lock; clean recovery after unclean shutdown

### 1.7 Documentation
- [ ] Root `README.md`: install, configure, run, test
- [ ] `sandy-docs/` updated to match the implementation (HLD/LLD contracts, status report refreshed)
- [ ] ADR-001…010 written as individual files in `sandy-docs/adr/`
- [ ] User guide: memory controls, approvals, privacy tiers, tools
- [ ] Legacy `docs/` archived and marked historical

### 1.8 Real-world usage (the gate that matters most)
- [ ] North-star met: owner has **≥ 3 useful turns on ≥ 5 of 7 days for 4 consecutive weeks**
      (measured from `metrics`; "useful" = used memory or a tool and not corrected)
- [ ] Owner-rated usefulness of proactive prompts ≥ 70%

---

## 2. Milestone gates (summary)

| Milestone | Must be true to close |
|---|---|
| **M0 Stabilize** | Plain `pytest` green; CI green; no test writes to `<repo>/data`; all P0 closed with regression tests; `sandy chat` works with Ollama |
| **M1 Intelligence pivot** | Intent acc ≥ 0.90; false refusals ≤ 3%; red-team 100%; v2 pipeline default; keyword modules deleted |
| **M2 Memory & knowledge** | recall@5 ≥ 0.85; retrieval p95 ≤ 150 ms at 100k; 30-day simulation shows no duplicate growth; `/why` works |
| **M3 Real agency** | ≥ 6 tools with contract tests; 0 unapproved medium+ executions; crash suite green; sandbox tests green |
| **M4 Interfaces** | API + WebSocket streaming; web UI covers chat/approvals/memory/tasks/ledger; owner uses it 1 week |
| **M5 Proactive loop** | Brief delivered 14 consecutive days; quiet hours respected; ≥ 70% useful proactive prompts |
| **M6 Hardening** | All of §1 green |

---

## 3. Per-feature Definition of Done (applies to every PR)

A feature or fix is done when:

1. **Behavior:** it works end-to-end from an interface (CLI/API), not only via internal calls.
2. **Consumer exists:** any data it computes is used by something the user can observe.
3. **Tests:** unit + integration tests added; named by behavior; no fixture literals in `src/`.
4. **Eval:** if it touches understanding, retrieval or guardrails, the relevant eval set is extended
   and thresholds still pass.
5. **Safety:** if it can cause side effects, it is a registered capability with a risk tier and
   approval-path tests.
6. **Observability:** logs with trace id; metrics for latency/errors where relevant.
7. **Docs:** contract changes reflected in `05-LLD`; issue closed in `03`; changelog entry.
8. **CI green.**

---

## 4. What "finished" does *not* mean

- It does **not** mean the 6,255-point capability map is implemented. That map is a long-term backlog
  (see `08-FUTURE-OPPORTUNITIES.md`).
- It does **not** mean multi-device, mobile, voice, finance or health. Those are post-v1 horizons.
- It does **not** mean zero known issues. P2/P3 items may remain if tracked in `03` with a milestone.

**v1.0 finished = a private assistant the owner relies on every day, which provably remembers, answers
from evidence, acts only with permission, and can be maintained and extended safely.**
