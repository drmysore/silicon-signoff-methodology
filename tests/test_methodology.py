"""Unit tests for silicon-signoff-methodology."""

from __future__ import annotations

import unittest

from methodology.ai_pr_gate import evaluate_pr_evidence
from methodology.waivers import audit_findings, evaluate_rule_roi, parse_waivers


class TestMethodology(unittest.TestCase):
    def test_waiver_audit_enforces_expiry_scope_and_metadata(self) -> None:
        findings = [
            {"tool": "lint", "block": "mxu", "rule_id": "UNUSEDSIGNAL", "severity": "WARNING", "file": "rtl/mxu.sv", "line": 1, "message": "unused"},
            {"tool": "cdc", "block": "noc", "rule_id": "UNSYNC_RESET", "severity": "ERROR", "file": "rtl/noc.sv", "line": 2, "message": "unsync"},
        ]
        waivers = parse_waivers(
            [
                {"waiver_id": "W1", "tool": "lint", "rule_id": "UNUSEDSIGNAL", "file_glob": "rtl/mxu.sv", "owner": "a@x.com", "ticket": "HW-1", "justification": "Valid documented observability hook", "expires": "2027-01-10", "human_approved": True},
                {"waiver_id": "W2", "tool": "cdc", "rule_id": "UNSYNC_RESET", "file_glob": "rtl/noc.sv", "owner": "b@x.com", "ticket": "HW-2", "justification": "Expired waiver should not apply", "expires": "2026-01-01", "max_severity": "ERROR", "human_approved": True},
                {"waiver_id": "W3", "tool": "lint", "rule_id": "*", "file_glob": "**/*", "owner": "c@x.com", "ticket": "HW-3", "justification": "Way too broad to allow in prod", "expires": "2027-01-10", "human_approved": True},
            ]
        )
        res = audit_findings(findings, waivers, today="2026-12-28")
        self.assertEqual(len(res.applied_waivers), 1)
        self.assertEqual(len(res.unwaived_findings), 1)
        self.assertEqual(len(res.expired), 1)
        self.assertEqual(len(res.overly_broad), 1)

    def test_rule_roi_recommends_removing_noisy_zero_yield_rule(self) -> None:
        roi = evaluate_rule_roi([{"rule_id": "NOISE", "escaped_or_real_bugs": 0, "waivers_granted": 12, "avg_ci_seconds": 180}])
        self.assertEqual(roi[0]["recommendation"], "REMOVE")

    def test_ai_pr_evidence_gate(self) -> None:
        good = evaluate_pr_evidence(
            {
                "pr_id": "PR-1",
                "author_type": "ai_agent",
                "spec_ref": "RFC-019",
                "sim_artifact_sha256": "0123456789abcdef",
                "new_unwaived_errors": 0,
                "coverage_delta_pct": 0.5,
                "new_waivers": 0,
                "deterministic_repro_cmd": "bazel test //...",
                "tests_executed": 10,
                "human_diff_review": True,
            }
        )
        self.assertTrue(good.approved)
        bad = evaluate_pr_evidence({"pr_id": "PR-2", "author_type": "ai_agent", "new_waivers": 1, "human_waiver_signoff": False})
        self.assertFalse(bad.approved)
        self.assertGreaterEqual(len(bad.blockers), 4)


if __name__ == "__main__":
    unittest.main()
