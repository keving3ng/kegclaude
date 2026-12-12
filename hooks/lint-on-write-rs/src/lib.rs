//! PostToolUse hook for Write|Edit: format JS/TS with biome, lint shell scripts with shellcheck.
//! Behaves identically to hooks/lint_on_write.py.

use std::env;
use std::fs::File;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc;
use std::thread;
use std::time::Duration;

use serde_json::{json, Value};

const SHELL_EXTENSIONS: [&str; 2] = ["sh", "bash"];
const BIOME_EXTENSIONS: [&str; 6] = ["js", "ts", "jsx", "tsx", "mjs", "cjs"];
const SHELL_SHEBANG_NAMES: [&str; 2] = ["sh", "bash"];
const TOOL_TIMEOUT: Duration = Duration::from_secs(20);
const SHEBANG_READ_BYTES: u64 = 200;
const GUIDANCE: &str = "Fix these shellcheck findings before presenting the script:";

/// Returns the file extension without the dot, or "" when there is none (like Python's `Path.suffix`).
fn suffix_of(path: &Path) -> &str {
    path.extension().and_then(|ext| ext.to_str()).unwrap_or("")
}

/// Pure shebang parser: does this first line name sh or bash (directly or via env)?
pub fn is_shell_shebang_line(first_line: &str) -> bool {
    let Some(rest) = first_line.strip_prefix("#!") else {
        return false;
    };
    let words: Vec<&str> = rest.split_whitespace().collect();
    let interpreter = match words.as_slice() {
        [first, second, ..] if first.ends_with("/env") => *second,
        [first, ..] => *first,
        [] => "",
    };
    let name = interpreter.rsplit('/').next().unwrap_or("");
    SHELL_SHEBANG_NAMES.contains(&name)
}

fn has_shell_shebang(path: &Path) -> bool {
    let Ok(file) = File::open(path) else {
        return false;
    };
    let mut head = Vec::new();
    if file.take(SHEBANG_READ_BYTES).read_to_end(&mut head).is_err() {
        return false;
    }
    let first_line = head.split(|byte| *byte == b'\n').next().unwrap_or(&[]);
    is_shell_shebang_line(&String::from_utf8_lossy(first_line))
}

pub fn is_biome_file(path: &Path) -> bool {
    BIOME_EXTENSIONS.contains(&suffix_of(path))
}

pub fn is_shell_script(path: &Path) -> bool {
    let suffix = suffix_of(path);
    SHELL_EXTENSIONS.contains(&suffix) || (suffix.is_empty() && has_shell_shebang(path))
}

/// Finds an executable on PATH, as `shutil.which` does.
fn find_on_path(name: &str) -> Option<PathBuf> {
    let path_var = env::var_os("PATH")?;
    env::split_paths(&path_var)
        .map(|dir| dir.join(name))
        .find(|candidate| candidate.is_file())
}

/// Runs `child` to completion, capturing stdout, killing it after the timeout.
/// Returns None on timeout or I/O failure.
fn collect_stdout(mut child: Child) -> Option<String> {
    let mut stdout = child.stdout.take()?;
    let (sender, receiver) = mpsc::channel();
    thread::spawn(move || {
        let mut bytes = Vec::new();
        let outcome = stdout.read_to_end(&mut bytes).map(|_| bytes);
        // The receiver may already have timed out; nothing to do then.
        let _ = sender.send(outcome);
    });
    let output = receiver.recv_timeout(TOOL_TIMEOUT);
    let finished = match output {
        Ok(Ok(bytes)) => Some(String::from_utf8_lossy(&bytes).into_owned()),
        Ok(Err(_)) | Err(_) => None,
    };
    if finished.is_none() {
        let _ = child.kill();
    }
    let _ = child.wait();
    finished
}

fn shellcheck_findings(path: &Path) -> String {
    let Some(binary) = find_on_path("shellcheck") else {
        return String::new();
    };
    let spawned = Command::new(binary)
        .args(["-f", "gcc"])
        .arg(path)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn();
    let Ok(child) = spawned else {
        return String::new();
    };
    collect_stdout(child).unwrap_or_default().trim().to_string()
}

fn format_with_biome(path: &Path) {
    let Some(binary) = find_on_path("biome") else {
        return;
    };
    let spawned = Command::new(binary)
        .args(["format", "--write"])
        .arg(path)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn();
    if let Ok(child) = spawned {
        let _ = collect_stdout(child);
    }
}

/// Extracts `tool_input.file_path` when it names an existing regular file.
pub fn file_path_from_payload(raw: &str) -> Option<PathBuf> {
    let payload: Value = serde_json::from_str(raw).ok()?;
    let file_path = payload.get("tool_input")?.get("file_path")?.as_str()?;
    if file_path.is_empty() {
        return None;
    }
    let path = PathBuf::from(file_path);
    path.is_file().then_some(path)
}

pub fn render_findings(findings: &str) -> String {
    let context = format!("{GUIDANCE}\n{findings}");
    json!({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}}).to_string()
}

/// Runs the hook for one payload and returns the text to print (None means print nothing).
pub fn run(raw_payload: &str) -> Option<String> {
    let path = file_path_from_payload(raw_payload)?;
    if is_biome_file(&path) {
        format_with_biome(&path);
        return None;
    }
    if !is_shell_script(&path) {
        return None;
    }
    let findings = shellcheck_findings(&path);
    if findings.is_empty() {
        return None;
    }
    Some(render_findings(&findings))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shebang_lines() {
        let cases = [
            ("#!/bin/bash", true),
            ("#!/bin/sh", true),
            ("#!/usr/bin/env bash", true),
            ("#!/usr/bin/env sh", true),
            ("#!/usr/bin/env python3", false),
            ("#!/usr/bin/python3", false),
            ("#!", false),
            ("echo hi", false),
            ("", false),
        ];
        for (line, expected) in cases {
            assert_eq!(is_shell_shebang_line(line), expected, "{line}");
        }
    }
}
