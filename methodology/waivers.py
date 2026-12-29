"""Schema-driven waiver registry & rule signal-to-noise evaluator.

Keeps exceptions owned, justified, scoped, and expiring across Lint, CDC, and
Formal tools — and flags noisy, low-value rules that slow engineers down more
than they prevent escaped bugs.
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import fnmatch
from typing import Any


@dataclasses.dataclass(frozen=True)
class Waiver:
    waiver_id: str
    tool: str
    rule_id: str
    file_glob: str
    owner: str
    ticket: str
    justification: str
    expires: str  # ISO YYYY-MM-DD
    max_severity: str = "WARNING"  # Cannot waive ERROR without explicit override
    human_approved: bool = True


@dataclasses.dataclass(frozen=True)
class WaiverAuditResult:
    valid_waivers: list[Waiver]
    expired: list[tuple[str, str]]
    missing_fields: list[tuple[str, str]]
    overly_broad: list[tuple[str, str]]
    unused: list[str]
    unwaived_findings: list[dict[str, Any]]
    applied_waivers: list[dict[str, Any]]


SEVERITY_RANK = {"INFO": 0, "WARNING": 1, "ERROR": 2}


def parse_waivers(raw: list[dict[str, Any]]) -> list[Waiver]:
    out = []
    for item in raw:
        out.append(
            Waiver(
                waiver_id=str(item.get("waiver_id", "")),
                tool=str(item.get("tool", "")).lower(),
                rule_id=str(item.get("rule_id", "")),
                file_glob=str(item.get("file_glob", "")),
                owner=str(item.get("owner", "")).strip(),
                ticket=str(item.get("ticket", "")).strip(),
                justification=str(item.get("justification", "")).strip(),
                expires=str(item.get("expires", "")).strip(),
                max_severity=str(item.get("max_severity", "WARNING")).upper(),
                human_approved=bool(item.get("human_approved", False)),
            )
        )
    return out


def audit_findings(
    findings: list[dict[str, Any]],
    waivers: list[Waiver],
    *,
    today: str = "2026-12-28",
) -> WaiverAuditResult:
    ref_date = dt.date.fromisoformat(today)
    expired: list[tuple[str, str]] = []
    missing_fields: list[tuple[str, str]] = []
    overly_broad: list[tuple[str, str]] = []
    valid_waivers: list[Waiver] = []

    for w in waivers:
        if not w.owner or not w.ticket or len(w.justification) < 15 or not w.human_approved:
            missing_fields.append((w.waiver_id, "missing owner, ticket, >=15-char justification, or human approval"))
            continue
        try:
            exp = dt.date.fromisoformat(w.expires)
        except ValueError:
            missing_fields.append((w.waiver_id, f"invalid ISO expiration date '{w.expires}'"))
            continue
        if exp < ref_date:
            expired.append((w.waiver_id, f"expired on {w.expires} (owner: {w.owner})"))
            continue
        if w.file_glob in {"*", "**", "**/*"} or w.rule_id == "*":
            overly_broad.append((w.waiver_id, f"overly broad scope rule={w.rule_id} glob={w.file_glob}"))
            continue
        valid_waivers.append(w)

    used_ids: set[str] = set()
    unwaived: list[dict[str, Any]] = []
    applied: list[dict[str, Any]] = []

    for f in findings:
        sev = str(f.get("severity", "INFO")).upper()
        if sev == "INFO":
            continue
        matched: Waiver | None = None
        for w in valid_waivers:
            if w.tool != str(f.get("tool", "")).lower():
                continue
            if w.rule_id != str(f.get("rule_id", "")):
                continue
            if not fnmatch.fnmatch(str(f.get("file", "")), w.file_glob):
                continue
            if SEVERITY_RANK.get(sev, 2) > SEVERITY_RANK.get(w.max_severity, 1):
                continue
            matched = w
            break
        if matched is not None:
            used_ids.add(matched.waiver_id)
            applied.append({"finding": f, "waiver_id": matched.waiver_id, "owner": matched.owner})
        else:
            unwaived.append(f)

    unused = [w.waiver_id for w in valid_waivers if w.waiver_id not in used_ids]
    return WaiverAuditResult(
        valid_waivers=valid_waivers,
        expired=expired,
        missing_fields=missing_fields,
        overly_broad=overly_broad,
        unused=unused,
        unwaived_findings=unwaived,
        applied_waivers=applied,
    )


def evaluate_rule_roi(rule_stats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Scores engineering rules on real bug catch yield vs. waiver/triage cost.

    Recommends 'KEEP', 'TUNE', or 'REMOVE' — embodying the principle that a
    process check that only slows engineers down should be removed, not enforced.
    """
    recommendations = []
    for r in rule_stats:
        bugs = int(r["escaped_or_real_bugs"])
        waived = int(r["waivers_granted"])
        ci_sec = float(r["avg_ci_seconds"])
        noise_ratio = waived / max(bugs + waived, 1)
        if bugs == 0 and (waived >= 5 or ci_sec >= 120):
            action = "REMOVE"
        elif noise_ratio >= 0.70:
            action = "TUNE"
        else:
            action = "KEEP"
        recommendations.append(
            {
                "rule_id": r["rule_id"],
                "real_bugs": bugs,
                "waivers_granted": waived,
                "avg_ci_seconds": ci_sec,
                "noise_ratio": round(noise_ratio, 3),
                "recommendation": action,
            }
        )
    return recommendations
