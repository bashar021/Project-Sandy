# Feature Coverage Report

This report is generated from all 6,255 numbered requirements in `features.md`.
Every feature has a primary phase. `low` and `family-inferred` mappings
must be reviewed during the owning phase's requirements gate; inferred
mappings use contiguous capability families. Assignment is not completion.

## Coverage invariant

- Numbered features parsed: **6,255**
- Missing feature IDs: **0**
- Features without a primary phase: **0**

## Primary ownership counts

| Phase | Name | Features |
| --- | --- | ---: |
| 1 | Sandy Core | 95 |
| 2 | Identity & Continuity | 250 |
| 3 | Memory & Personal Knowledge | 747 |
| 4 | Context & Perception | 580 |
| 5 | Interaction & Communication | 616 |
| 6 | Agency & Action | 372 |
| 7 | Reasoning, Decision & Planning | 899 |
| 8 | Research, Learning & Creativity | 842 |
| 9 | Life Intelligence | 935 |
| 10 | Financial, Business & Professional Intelligence | 626 |
| 11 | Multi-Agent Intelligence & Self-Improvement | 241 |
| 12 | Unified Autonomous Sandy | 52 |

## Mapping confidence

| Confidence | Count |
| --- | ---: |
| family-inferred | 895 |
| high | 739 |
| low | 1815 |
| manual | 5 |
| medium | 2801 |

## Review policy

1. Review every `low` and `family-inferred` row during the corresponding phase's requirements gate.
2. Add reviewed exceptions to `OVERRIDES` and regenerate.
3. A mapped feature is planned, not implemented, until its phase acceptance closes.
4. Cross-domain features require both the primary and supporting phase contracts.
