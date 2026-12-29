"""Signoff evidence gate for AI-agent-written RTL, DV, and methodology PRs.

Applies the same (or stricter) evidence rules to AI-generated diffs:
- Linked specification / requirement ID
- Deterministic verification command + SHA-256 artifact digest
- Zero new unwaived ERROR findings (Lint / CDC / Formal)
- Assertion/coverage delta >= 0
- Human reviewer approval required whenever any waiver is added/changed
"""

from __future__ import annotations

import dataclasses
from typing import Any


@dataclasses.dataclass(frozen=True)
class GateOutcome:
    pr_id: str
    author_type: str
    approved: bool
    blockers: list[str]
    warnings: list[str]


def evaluate_pr_evidence(pr: dict[str, Any]) -> GateOutcome:
    pr_id = str(pr.get("pr_id", "unknown"))
    author_type = str(pr.get("author_type", "human"))
    blockers: list[str] = []
    warnings: list[str] = []

    if not str(pr.get("spec_ref", "")).strip():
        blockers.append("Missing linked specification/RFC reference (spec_ref).")

    artifact_sha = str(pr.get("sim_artifact_sha256", "")).strip()
    if len(artifact_sha) < 16:
        blockers.append("Missing deterministic simulation/formal artifact SHA-256 digest.")

    if int(pr.get("new_unwaived_errors", 0)) > 0:
        blockers.append(f"Introduces {pr['new_unwaived_errors']} unwaived ERROR finding(s).")

    cov_delta = float(pr.get("coverage_delta_pct", 0.0))
    if cov_delta < 0.0:
        blockers.append(f"Coverage regressed by {cov_delta:.2f}%.")

    if int(pr.get("new_waivers", 0)) > 0 and not bool(pr.get("human_waiver_signoff", False)):
        blockers.append("Waiver additions require explicit human DRI signoff.")

    if author_type == "ai_agent":
        if not bool(pr.get("deterministic_repro_cmd")):
            blockers.append("AI-written PR must attach deterministic reproduction command.")
        if int(pr.get("tests_executed", 0)) <= 0:
            blockers.append("AI-written PR must report >0 executed verification tests.")
        if not bool(pr.get("human_diff_review", False)):
            warnings.append("Awaiting human reviewer acknowledgment before merge.")

    return GateOutcome(
        pr_id=pr_id,
        author_type=author_type,
        approved=len(blockers) == 0,
        blockers=blockers,
        warnings=warnings,
    )
