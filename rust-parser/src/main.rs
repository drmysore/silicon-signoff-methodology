use std::env;
use std::fs;
use std::io::{self, Write};
use std::process;

use signoff_parser::parse_report_text;

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        eprintln!("Usage: signoff_parser <report_file> [more_files...]");
        process::exit(2);
    }
    let stdout = io::stdout();
    let mut handle = stdout.lock();
    for path in &args[1..] {
        let content = match fs::read_to_string(path) {
            Ok(c) => c,
            Err(e) => {
                eprintln!("Failed to read {}: {}", path, e);
                process::exit(1);
            }
        };
        for finding in parse_report_text(&content) {
            writeln!(handle, "{}", finding.to_json()).unwrap();
        }
    }
}
