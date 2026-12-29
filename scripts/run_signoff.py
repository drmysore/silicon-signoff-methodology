"""Runs the end-to-end Rust parser -> Python waiver audit -> AI PR gate -> HTML dashboard pipeline."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from methodology.ai_pr_gate import evaluate_pr_evidence  # noqa: E402
from methodology.dashboard import render_dashboard_html  # noqa: E402
from methodology.waivers import audit_findings, evaluate_rule_roi, parse_waivers  # noqa: E402


def main() -> int:
    rust_bin = ROOT / "rust-parser" / "target" / "release" / "signoff_parser"
    if not rust_bin.exists():
        rust_bin = ROOT / "rust-parser" / "target" / "debug" / "signoff_parser"
    if not rust_bin.exists():
        subprocess.run(["cargo", "build", "--release", "--manifest-path", str(ROOT / "rust-parser" / "Cargo.toml")], check=True)
        rust_bin = ROOT / "rust-parser" / "target" / "release" / "signoff_parser"

    proc = subprocess.run([str(rust_bin), str(ROOT / "sample_reports" / "ci_run.log")], capture_output=True, text=True, check=True)
    findings = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    waivers = parse_waivers(json.loads((ROOT / "waivers" / "registry.json").read_text(encoding="utf-8")))
    audit = audit_findings(findings, waivers, today="2026-12-28")

    rule_roi = evaluate_rule_roi(
        [
            {"rule_id": "UNSYNC_RESET", "escaped_or_real_bugs": 6, "waivers_granted": 0, "avg_ci_seconds": 18},
            {"rule_id": "SVA_NO_STALL", "escaped_or_real_bugs": 4, "waivers_granted": 1, "avg_ci_seconds": 45},
            {"rule_id": "WIDTH", "escaped_or_real_bugs": 2, "waivers_granted": 7, "avg_ci_seconds": 12},
            {"rule_id": "LEGACY_INDENT_CHECK", "escaped_or_real_bugs": 0, "waivers_granted": 19, "avg_ci_seconds": 140},
        ]
    )
    sample_prs = [
        {
            "pr_id": "PR-812",
            "author_type": "ai_agent",
            "spec_ref": "RFC-019",
            "sim_artifact_sha256": "9f86d081884c7d659a2feaa0c55ad015",
            "new_unwaived_errors": 0,
            "coverage_delta_pct": 1.4,
            "new_waivers": 0,
            "deterministic_repro_cmd": "bazel test //rtl:mxu_tile_sva_test",
            "tests_executed": 42,
            "human_diff_review": True,
        },
        {
            "pr_id": "PR-813",
            "author_type": "ai_agent",
            "spec_ref": "RFC-014",
            "sim_artifact_sha256": "",
            "new_unwaived_errors": 1,
            "coverage_delta_pct": -0.5,
            "new_waivers": 1,
            "human_waiver_signoff": False,
            "deterministic_repro_cmd": "",
            "tests_executed": 0,
        },
    ]
    pr_outcomes = [evaluate_pr_evidence(pr) for pr in sample_prs]
    traceability = [
        {"req_id": "REQ-MXU-01", "description": "Accumulator never overflows under MXFP4 worst-case", "sva_check": "SVA_NO_OVERFLOW", "artifact_sha": "7c2f91ab3d40", "status": "PROVED"},
        {"req_id": "REQ-DMA-02", "description": "DMA ring buffer drains within 16 cycles", "sva_check": "SVA_NO_STALL", "artifact_sha": "4a10e82bc112", "status": "CEX_FOUND"},
    ]

    html_out = render_dashboard_html(
        findings=findings,
        audit=audit,
        rule_roi=rule_roi,
        pr_outcomes=pr_outcomes,
        traceability=traceability,
    )
    out_dir = ROOT / "artifacts"
    out_dir.mkdir(exist_ok=True)
    (out_dir / "signoff_dashboard.html").write_text(html_out, encoding="utf-8")

    summary = {
        "findings_parsed": len(findings),
        "waivers_applied": len(audit.applied_waivers),
        "unwaived_findings": len(audit.unwaived_findings),
        "expired_waivers": [w[0] for w in audit.expired],
        "overly_broad_waivers": [w[0] for w in audit.overly_broad],
        "invalid_waivers": [w[0] for w in audit.missing_fields],
        "unused_waivers": audit.unused,
        "rules_to_remove": [r["rule_id"] for r in rule_roi if r["recommendation"] == "REMOVE"],
        "pr_verdicts": {p.pr_id: p.approved for p in pr_outcomes},
        "dashboard_path": "artifacts/signoff_dashboard.html",
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
