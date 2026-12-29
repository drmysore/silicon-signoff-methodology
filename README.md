# silicon-signoff-methodology

**Automated Lint, CDC & Formal/SVA Waiver Governance, AI-Written PR Evidence Gates, Rule Signal-to-Noise ROI, and Traceable Signoff Dashboards (Rust + Python + Bazel)**

[![CI](https://github.com/drmysore/silicon-signoff-methodology/actions/workflows/ci.yml/badge.svg)](https://github.com/drmysore/silicon-signoff-methodology/actions)
[![Rust](https://img.shields.io/badge/Rust-zero--dep%20parser-orange.svg)](rust-parser/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](methodology/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Design philosophy:** Methodology tooling succeeds when engineers spend *less* time on process over time, not more. This repo turns raw CI/regression logs into automated signoff evidence—and quantitatively flags low-yield rules to **remove** instead of enforcing them.

---

## Pipeline

```mermaid
flowchart LR
    R["Lint / CDC / Formal / Verilator Logs"] --> RP["signoff_parser (Rust)<br/>Canonical JSONL records"]
    W["waivers/registry.json"] --> WA["Waiver Auditor (Python)<br/>Expiry, owner, ticket, scope"]
    RP --> WA
    S["Rule Stats<br/>(real bugs vs waivers vs CI time)"] --> ROI["Rule ROI Evaluator<br/>KEEP / TUNE / REMOVE"]
    PR["Human & AI-Agent PRs"] --> GATE["AI PR Evidence Gate<br/>Spec ref, SHA-256 artifact,<br/>coverage delta, human waiver signoff"]
    WA --> DASH["signoff_dashboard.html<br/>Block readiness & DO-254-style traceability"]
    ROI --> DASH
    GATE --> DASH
```

---

## Verified End-to-End Run Output

Run `python3 scripts/run_signoff.py` after `cargo test --manifest-path rust-parser/Cargo.toml`:

- **Findings parsed (Rust release binary):** `7` (canonical Lint/CDC/Formal + Verilator `%Warning-CASEINCOMPLETE` formats)
- **Waivers applied:** `1` (`W-101` — valid, owned, ticketed, unexpired)
- **Unwaived findings:** `5`
- **Defective waivers automatically caught:**
  - Expired: `W-102`
  - Overly broad (`*` / `**/*`): `W-103`
  - Missing metadata / short justification / unapproved: `W-104`
  - Unused / stale: `W-105`
- **Rule flagged for removal (0 real bugs, 19 waivers, 140s CI cost):** `LEGACY_INDENT_CHECK`
- **AI PR Gate verdicts:** `PR-812` → `PASS`, `PR-813` → `BLOCK` (missing artifact hash, unwaived error, negative coverage delta, unapproved waiver)

---

## Quickstart

```bash
cargo test --manifest-path rust-parser/Cargo.toml
python3 -m unittest discover -s tests -v
python3 scripts/run_signoff.py
# Open artifacts/signoff_dashboard.html
```
