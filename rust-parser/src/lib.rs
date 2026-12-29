//! Canonical parser for Verilator/SpyGlass-style Lint, CDC, and Formal/SVA reports.
//! Zero external crates — compiles cleanly anywhere and emits deterministic JSON.

use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Finding {
    pub tool: String,
    pub block: String,
    pub rule_id: String,
    pub severity: String, // "ERROR" | "WARNING" | "INFO"
    pub file: String,
    pub line: usize,
    pub message: String,
}

fn json_escape(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c => out.push(c),
        }
    }
    out
}

impl Finding {
    pub fn to_json(&self) -> String {
        format!(
            "{{\"tool\":\"{}\",\"block\":\"{}\",\"rule_id\":\"{}\",\"severity\":\"{}\",\"file\":\"{}\",\"line\":{},\"message\":\"{}\"}}",
            json_escape(&self.tool),
            json_escape(&self.block),
            json_escape(&self.rule_id),
            json_escape(&self.severity),
            json_escape(&self.file),
            self.line,
            json_escape(&self.message)
        )
    }
}

/// Parses pipe/colon-delimited Lint/CDC lines:
/// `LINT|mxu_tile|ERROR|WIDTH|rtl/mxu_tile.sv:42|Operator expects 32 bits`
/// `CDC|noc_router|ERROR|UNSYNC_RESET|rtl/noc_router.sv:18|Async reset crosses clk_a->clk_b`
/// `FORMAL|mxu_tile|PASS|SVA_NO_OVERFLOW|sva/mxu_tile_sva.sv:12|Bounded k=16 proved`
/// `FORMAL|dma_eng|FAIL|SVA_NO_STALL|sva/dma_sva.sv:29|Counterexample at cycle 9`
/// Also parses Verilator `%Error-RULE: file:line:col: msg` and `%Warning-RULE: ...` syntax.
pub fn parse_report_text(text: &str) -> Vec<Finding> {
    let mut findings = Vec::new();
    for raw in text.lines() {
        let line = raw.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        if line.starts_with("%Error-") || line.starts_with("%Warning-") {
            if let Some(f) = parse_verilator_line(line) {
                findings.push(f);
            }
            continue;
        }
        let parts: Vec<&str> = line.splitn(6, '|').collect();
        if parts.len() != 6 {
            continue;
        }
        let tool = parts[0].to_ascii_lowercase();
        let block = parts[1].to_string();
        let raw_sev = parts[2].to_ascii_uppercase();
        let severity = match raw_sev.as_str() {
            "ERROR" | "FAIL" | "VIOLATION" => "ERROR".to_string(),
            "WARNING" | "WARN" | "UNKNOWN" | "TIMEOUT" => "WARNING".to_string(),
            "PASS" | "PROVED" | "INFO" => "INFO".to_string(),
            _ => "WARNING".to_string(),
        };
        let rule_id = parts[3].to_string();
        let (file, ln) = split_file_line(parts[4]);
        let message = parts[5].to_string();
        findings.push(Finding {
            tool,
            block,
            rule_id,
            severity,
            file,
            line: ln,
            message,
        });
    }
    findings
}

fn parse_verilator_line(line: &str) -> Option<Finding> {
    let (sev, rest) = if let Some(r) = line.strip_prefix("%Error-") {
        ("ERROR", r)
    } else if let Some(r) = line.strip_prefix("%Warning-") {
        ("WARNING", r)
    } else {
        return None;
    };
    let (rule_id, after_rule) = rest.split_once(':')?;
    let after_rule = after_rule.trim();
    let mut segs = after_rule.splitn(4, ':');
    let file = segs.next()?.trim().to_string();
    let line_no = segs.next()?.trim().parse::<usize>().unwrap_or(0);
    let _col_or_msg = segs.next().unwrap_or("");
    let message = segs.next().unwrap_or(_col_or_msg).trim().to_string();
    let block = file
        .rsplit('/')
        .next()
        .unwrap_or("unknown")
        .trim_end_matches(".sv")
        .trim_end_matches(".v")
        .to_string();
    Some(Finding {
        tool: "verilator".to_string(),
        block,
        rule_id: rule_id.trim().to_string(),
        severity: sev.to_string(),
        file,
        line: line_no,
        message,
    })
}

fn split_file_line(loc: &str) -> (String, usize) {
    if let Some((f, l)) = loc.rsplit_once(':') {
        if let Ok(n) = l.parse::<usize>() {
            return (f.to_string(), n);
        }
    }
    (loc.to_string(), 0)
}

pub fn summarize_counts(findings: &[Finding]) -> BTreeMap<(String, String), usize> {
    let mut map = BTreeMap::new();
    for f in findings {
        *map.entry((f.block.clone(), f.severity.clone())).or_insert(0) += 1;
    }
    map
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_canonical_and_verilator_lines() {
        let sample = "\
# comment
LINT|mxu_tile|WARNING|WIDTH|rtl/mxu_tile.sv:42|Operator expects 32 bits
CDC|noc_router|ERROR|UNSYNC_RESET|rtl/noc_router.sv:18|Async reset crosses clk_a->clk_b
FORMAL|mxu_tile|PASS|SVA_NO_OVERFLOW|sva/mxu_tile_sva.sv:12|Bounded k=16 proved
FORMAL|dma_eng|FAIL|SVA_NO_STALL|sva/dma_sva.sv:29|Counterexample at cycle 9
%Warning-UNUSEDSIGNAL: rtl/fifo_ctrl.sv:11:12: Signal is not used: 'dbg_cnt'
";
        let findings = parse_report_text(sample);
        assert_eq!(findings.len(), 5);
        assert_eq!(findings[1].severity, "ERROR");
        assert_eq!(findings[2].severity, "INFO");
        assert_eq!(findings[3].rule_id, "SVA_NO_STALL");
        assert_eq!(findings[4].tool, "verilator");
        assert_eq!(findings[4].block, "fifo_ctrl");
        assert_eq!(findings[4].line, 11);
        assert!(findings[0].to_json().contains("\"rule_id\":\"WIDTH\""));
    }
}
