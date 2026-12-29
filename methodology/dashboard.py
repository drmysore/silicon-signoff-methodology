"""Generates a self-contained HTML signoff evidence dashboard from CI artifacts."""

from __future__ import annotations

import html
from typing import Any

from .ai_pr_gate import GateOutcome
from .waivers import WaiverAuditResult


def render_dashboard_html(
    *,
    findings: list[dict[str, Any]],
    audit: WaiverAuditResult,
    rule_roi: list[dict[str, Any]],
    pr_outcomes: list[GateOutcome],
    traceability: list[dict[str, str]],
) -> str:
    blocks: dict[str, dict[str, int]] = {}
    for f in findings:
        b = blocks.setdefault(str(f["block"]), {"ERROR": 0, "WARNING": 0, "INFO": 0, "UNWAIVED": 0})
        sev = str(f["severity"]).upper()
        b[sev] = b.get(sev, 0) + 1
    for uf in audit.unwaived_findings:
        blocks.setdefault(str(uf["block"]), {"ERROR": 0, "WARNING": 0, "INFO": 0, "UNWAIVED": 0})["UNWAIVED"] += 1

    block_rows = "".join(
        f"<tr><td><code>{html.escape(name)}</code></td>"
        f"<td>{c['ERROR']}</td><td>{c['WARNING']}</td><td>{c['INFO']}</td>"
        f"<td class='{'bad' if c['UNWAIVED'] else 'ok'}'>{c['UNWAIVED']}</td>"
        f"<td class='{'bad' if c['UNWAIVED'] else 'ok'}'>{'BLOCKED' if c['UNWAIVED'] else 'SIGNOFF READY'}</td></tr>"
        for name, c in sorted(blocks.items())
    )
    roi_rows = "".join(
        f"<tr><td><code>{html.escape(r['rule_id'])}</code></td><td>{r['real_bugs']}</td>"
        f"<td>{r['waivers_granted']}</td><td>{r['avg_ci_seconds']}s</td>"
        f"<td>{r['noise_ratio']:.1%}</td>"
        f"<td class='{'bad' if r['recommendation']=='REMOVE' else ('warn' if r['recommendation']=='TUNE' else 'ok')}'>{r['recommendation']}</td></tr>"
        for r in rule_roi
    )
    pr_rows = "".join(
        f"<tr><td><code>{html.escape(p.pr_id)}</code></td><td>{html.escape(p.author_type)}</td>"
        f"<td class='{'ok' if p.approved else 'bad'}'>{'PASS' if p.approved else 'BLOCK'}</td>"
        f"<td>{html.escape('; '.join(p.blockers + p.warnings) or 'All evidence checks satisfied')}</td></tr>"
        for p in pr_outcomes
    )
    trace_rows = "".join(
        f"<tr><td><code>{html.escape(t['req_id'])}</code></td><td>{html.escape(t['description'])}</td>"
        f"<td><code>{html.escape(t['sva_check'])}</code></td><td><code>{html.escape(t['artifact_sha'])}</code></td>"
        f"<td class='{'ok' if t['status']=='PROVED' else 'bad'}'>{html.escape(t['status'])}</td></tr>"
        for t in traceability
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Silicon Signoff Evidence Dashboard</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 2rem; line-height: 1.5; }}
  h1, h2 {{ color: #f8fafc; }}
  .grid {{ display: grid; grid-template-columns: repeat(4, minmax(150px, 1fr)); gap: 1rem; margin: 1.25rem 0 2rem; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 1rem; }}
  .card .num {{ font-size: 1.8rem; font-weight: 700; margin-top: 0.25rem; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 2rem; background: #1e293b; border-radius: 8px; overflow: hidden; }}
  th, td {{ padding: 0.65rem 0.85rem; border-bottom: 1px solid #334155; text-align: left; font-size: 0.9rem; }}
  th {{ background: #0b1220; color: #94a3b8; font-weight: 600; }}
  .ok {{ color: #4ade80; font-weight: 600; }}
  .warn {{ color: #fbbf24; font-weight: 600; }}
  .bad {{ color: #f87171; font-weight: 600; }}
  code {{ background: #0b1220; padding: 0.1rem 0.35rem; border-radius: 4px; color: #93c5fd; }}
</style>
</head>
<body>
<h1>Silicon Signoff Evidence Dashboard</h1>
<p>Automated block readiness, waiver hygiene, AI-agent PR gates, rule signal-to-noise ROI, and requirement traceability.</p>
<div class="grid">
  <div class="card"><div>Total Findings</div><div class="num">{len(findings)}</div></div>
  <div class="card"><div>Unwaived Findings</div><div class="num {'bad' if audit.unwaived_findings else 'ok'}">{len(audit.unwaived_findings)}</div></div>
  <div class="card"><div>Expired / Invalid Waivers</div><div class="num {'bad' if (audit.expired or audit.missing_fields or audit.overly_broad) else 'ok'}">{len(audit.expired)+len(audit.missing_fields)+len(audit.overly_broad)}</div></div>
  <div class="card"><div>AI PRs Blocked</div><div class="num">{sum(1 for p in pr_outcomes if not p.approved)}/{len(pr_outcomes)}</div></div>
</div>
<h2>Block Signoff Readiness</h2>
<table><tr><th>Block</th><th>Error</th><th>Warning</th><th>Info</th><th>Unwaived</th><th>Status</th></tr>{block_rows}</table>
<h2>AI-Written PR Evidence Gates</h2>
<table><tr><th>PR</th><th>Author</th><th>Verdict</th><th>Details</th></tr>{pr_rows}</table>
<h2>Rule Process-Cost vs. Bug-Catch ROI</h2>
<table><tr><th>Rule</th><th>Real Bugs</th><th>Waivers</th><th>Avg CI Cost</th><th>Noise Ratio</th><th>Action</th></tr>{roi_rows}</table>
<h2>Requirement → SVA → Artifact Traceability</h2>
<table><tr><th>Req ID</th><th>Requirement</th><th>SVA / Check</th><th>Artifact SHA</th><th>Status</th></tr>{trace_rows}</table>
</body>
</html>
"""
