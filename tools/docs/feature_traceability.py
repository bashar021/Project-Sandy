"""Generate feature-to-phase traceability for Sandy's numbered feature catalogue.

This is documentation tooling, not Sandy runtime code. It assigns every numbered
feature a primary owner and supporting phases using auditable keyword rules.
Reviewers can override individual assignments in OVERRIDES below.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

DOCS_ROOT = Path(__file__).resolve().parents[2] / "docs"
FEATURES = DOCS_ROOT / "requirements" / "catalogue" / "features.md"
OUTPUT = DOCS_ROOT / "roadmap" / "FEATURE_TO_PHASE_TRACEABILITY.csv"
REPORT = DOCS_ROOT / "roadmap" / "FEATURE_COVERAGE_REPORT.md"

PHASE_NAMES = {
    1: "Sandy Core",
    2: "Identity & Continuity",
    3: "Memory & Personal Knowledge",
    4: "Context & Perception",
    5: "Interaction & Communication",
    6: "Agency & Action",
    7: "Reasoning, Decision & Planning",
    8: "Research, Learning & Creativity",
    9: "Life Intelligence",
    10: "Financial, Business & Professional Intelligence",
    11: "Multi-Agent Intelligence & Self-Improvement",
    12: "Unified Autonomous Sandy",
}

KEYWORDS = {
    1: ["core", "runtime", "kernel", "file", "storage", "database", "configuration", "logging", "error", "macbook", "local"],
    2: ["identity", "continuity", "session", "restart", "recovery", "migration", "same sandy", "state synchronization"],
    3: ["memory", "remember", "recall", "knowledge", "provenance", "history", "timeline", "correction", "supersession", "personal graph", "fact", "preference"],
    4: ["context", "perception", "environment", "location", "device awareness", "screen", "image", "visual", "audio", "speech", "sensor", "situation"],
    5: ["communication", "message", "messaging", "email", "chat", "voice", "meeting", "notification", "personality", "tone", "empathy", "interface", "conversation", "recipient", "inbox"],
    6: ["action", "execute", "execution", "workflow", "approval", "permission", "autonomy", "proactive", "automation", "tool", "send", "call"],
    7: ["decision", "planning", "plan", "prediction", "forecast", "scenario", "uncertainty", "risk", "priority", "goal", "meaning", "what-if"],
    8: ["research", "search", "source", "evidence", "learning", "teach", "education", "creative", "creativity", "writing", "design", "idea", "skill"],
    9: ["life", "routine", "habit", "health", "wellness", "sleep", "energy", "relationship", "social", "household", "travel", "appointment", "journal", "legacy", "family", "home"],
    10: ["financial", "finance", "money", "expense", "income", "budget", "account", "tax", "insurance", "business", "professional", "sales", "customer", "revenue", "profit", "market", "investment", "asset", "liability", "debt", "loan", "credit", "interest", "cash", "invoice", "receipt", "contract", "purchase", "price", "vendor"],
    11: ["multi-agent", "agent", "capability", "resource", "cost", "metacognition", "self-improvement", "self improvement", "evaluation", "experiment", "provider routing"],
    12: ["mobile", "cross-device", "distributed", "cloud", "always-online", "remote device", "portable", "failover", "unified", "persistent entity", "autonomous sandy"],
}

OVERRIDES: dict[int, int] = {
    16: 11,   # Continuous learning is governed improvement; Phase 8 supports learning content.
    17: 3,    # Personal memory authority.
    19: 3,    # Durable life-context memory authority; Phase 9 consumes it.
    603: 10,  # Debt planning belongs to financial intelligence with Phase 7 support.
    606: 10,  # Installment awareness is financial-state intelligence.
}

# Add a feature ID only after its exact catalogue requirement has feature-level
# acceptance evidence. Closing a phase does not automatically complete every
# catalogue statement that maps to that phase.
COMPLETED_FEATURES: set[int] = set()
FEATURE_RE = re.compile(r"^(\d+)\.\s+(.+?)(?:\s+—\s+(.+))?$")


def score_feature(text: str) -> dict[int, int]:
    lowered = text.lower()
    scores: dict[int, int] = {}
    for phase, terms in KEYWORDS.items():
        score = sum(3 if lowered.startswith(term) else 1 for term in terms if term in lowered)
        if score:
            scores[phase] = score
    return scores


def classify(feature_id: int, text: str) -> tuple[int, list[int], str, str]:
    if feature_id in OVERRIDES:
        primary = OVERRIDES[feature_id]
        return primary, [], "manual", "Explicit reviewed override"
    scores = score_feature(text)
    if not scores:
        return 12, [], "unmapped", "No keyword owner; assigned to final integration pending family inference"
    ranked = sorted(scores, key=lambda phase: (-scores[phase], phase))
    primary = ranked[0]
    supporting = ranked[1:4]
    top = scores[primary]
    confidence = "high" if top >= 4 else "medium" if top >= 2 else "low"
    rationale = f"Matched Phase {primary} capability vocabulary; scores={scores}"
    return primary, supporting, confidence, rationale


def main() -> None:
    rows = []
    for raw in FEATURES.read_text(encoding="utf-8").splitlines():
        match = FEATURE_RE.match(raw.strip())
        if not match:
            continue
        feature_id = int(match.group(1))
        title = match.group(2).strip()
        description = (match.group(3) or "").strip()
        primary, supporting, confidence, rationale = classify(feature_id, f"{title} {description}")
        rows.append({
            "feature_id": feature_id,
            "feature_title": title,
            "primary_phase": primary,
            "primary_phase_name": PHASE_NAMES[primary],
            "supporting_phases": ";".join(map(str, supporting)),
            "mapping_confidence": confidence,
            "implementation_status": "existing-phase-review" if primary <= 3 else "planned",
            "is_completed": "YES" if feature_id in COMPLETED_FEATURES else "NO",
            "rationale": rationale,
        })

    # The catalogue is intentionally arranged in contiguous capability families.
    # For weak single-keyword/no-keyword rows, use the nearest stronger rows as
    # family anchors rather than assigning an arbitrary final-integration owner.
    strong_indexes = [
        index for index, row in enumerate(rows)
        if row["mapping_confidence"] in {"high", "medium"}
    ]
    for index, row in enumerate(rows):
        if row["mapping_confidence"] != "unmapped":
            continue
        nearest = min(strong_indexes, key=lambda anchor: abs(anchor - index))
        anchor = rows[nearest]
        original = int(row["primary_phase"])
        primary = int(anchor["primary_phase"])
        row["primary_phase"] = primary
        row["primary_phase_name"] = PHASE_NAMES[primary]
        support = [phase for phase in [original, int(anchor["primary_phase"])] if phase != primary]
        row["supporting_phases"] = ";".join(map(str, dict.fromkeys(support)))
        row["mapping_confidence"] = "family-inferred"
        row["rationale"] = (
            f"Inherited contiguous capability family from feature "
            f"{anchor['feature_id']} ({anchor['primary_phase_name']})"
        )

    if len(rows) != 6255 or [row["feature_id"] for row in rows] != list(range(1, 6256)):
        raise SystemExit("Feature catalogue is incomplete or not sequential; refusing to publish traceability")

    with OUTPUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    by_phase = Counter(row["primary_phase"] for row in rows)
    by_confidence = Counter(row["mapping_confidence"] for row in rows)
    report = [
        "# Feature Coverage Report",
        "",
        "This report is generated from all 6,255 numbered requirements in `features.md`.",
        "Every feature has a primary phase. `low` and `family-inferred` mappings",
        "must be reviewed during the owning phase's requirements gate; inferred",
        "mappings use contiguous capability families. Assignment is not completion.",
        "",
        "## Coverage invariant",
        "",
        "- Numbered features parsed: **6,255**",
        "- Missing feature IDs: **0**",
        "- Features without a primary phase: **0**",
        "",
        "## Primary ownership counts",
        "",
        "| Phase | Name | Features |",
        "| --- | --- | ---: |",
    ]
    report.extend(f"| {phase} | {PHASE_NAMES[phase]} | {by_phase[phase]} |" for phase in range(1, 13))
    report.extend(["", "## Mapping confidence", "", "| Confidence | Count |", "| --- | ---: |"])
    report.extend(f"| {name} | {count} |" for name, count in sorted(by_confidence.items()))
    report.extend([
        "",
        "## Review policy",
        "",
        "1. Review every `low` and `family-inferred` row during the corresponding phase's requirements gate.",
        "2. Add reviewed exceptions to `OVERRIDES` and regenerate.",
        "3. A mapped feature is planned, not implemented, until its phase acceptance closes.",
        "4. Cross-domain features require both the primary and supporting phase contracts.",
    ])
    REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
