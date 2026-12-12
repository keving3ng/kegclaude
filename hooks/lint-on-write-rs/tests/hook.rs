//! Behaviour tests mirroring hooks/tests/test_lint_on_write.py. Run the real binary.

use std::fs;
use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use serde_json::Value;

const BAD_SCRIPT: &str = "#!/usr/bin/env bash\nname=$1\necho $name\n";
const CLEAN_SCRIPT: &str = "#!/usr/bin/env bash\nname=\"$1\"\necho \"$name\"\n";
const GUIDANCE: &str = "Fix these shellcheck findings before presenting the script";

struct Output {
    code: Option<i32>,
    stdout: String,
}

fn run_with_stdin(stdin_text: &str, path_env: Option<&Path>) -> Output {
    let mut command = Command::new(env!("CARGO_BIN_EXE_lint-on-write"));
    command.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    if let Some(dir) = path_env {
        command.env("PATH", dir);
    }
    let mut child = command.spawn().expect("spawn hook");
    child.stdin.take().expect("stdin").write_all(stdin_text.as_bytes()).expect("write stdin");
    let result = child.wait_with_output().expect("wait");
    Output { code: result.status.code(), stdout: String::from_utf8_lossy(&result.stdout).into_owned() }
}

fn run_hook(file_path: &Path, path_env: Option<&Path>) -> Output {
    let payload = serde_json::json!({"tool_name": "Write", "tool_input": {"file_path": file_path}});
    run_with_stdin(&payload.to_string(), path_env)
}

fn tool_available(name: &str) -> bool {
    Command::new(name).arg("--version").stdout(Stdio::null()).stderr(Stdio::null()).status().is_ok()
}

fn scratch_dir(test_name: &str) -> PathBuf {
    let dir = std::env::temp_dir().join(format!("lint-on-write-{}-{test_name}", std::process::id()));
    fs::create_dir_all(&dir).expect("create dir");
    dir
}

fn write_file(dir: &Path, name: &str, text: &str) -> PathBuf {
    let path = dir.join(name);
    fs::write(&path, text).expect("write file");
    path
}

#[test]
fn unquoted_variable_returns_sc2086_to_the_agent() {
    if !tool_available("shellcheck") {
        return;
    }
    let dir = scratch_dir("sc2086");
    let result = run_hook(&write_file(&dir, "bad.sh", BAD_SCRIPT), None);
    assert_eq!(result.code, Some(0));
    let parsed: Value = serde_json::from_str(&result.stdout).expect("json output");
    let output = &parsed["hookSpecificOutput"];
    assert_eq!(output["hookEventName"], "PostToolUse");
    let context = output["additionalContext"].as_str().expect("context");
    assert!(context.contains("SC2086"));
    assert!(context.contains(GUIDANCE));
}

#[test]
fn clean_script_returns_nothing() {
    if !tool_available("shellcheck") {
        return;
    }
    let dir = scratch_dir("clean");
    let result = run_hook(&write_file(&dir, "clean.sh", CLEAN_SCRIPT), None);
    assert_eq!((result.code, result.stdout.as_str()), (Some(0), ""));
}

#[test]
fn shell_scripts_are_found_by_extension_or_shebang() {
    if !tool_available("shellcheck") {
        return;
    }
    let dir = scratch_dir("detect");
    for name in ["deploy", "tool.bash", "tool.sh"] {
        let result = run_hook(&write_file(&dir, name, BAD_SCRIPT), None);
        assert!(result.stdout.contains("SC2086"), "{name}");
    }
}

#[test]
fn non_shell_files_are_ignored() {
    let dir = scratch_dir("ignored");
    let cases = [
        ("notes.md", BAD_SCRIPT),
        ("data.txt", BAD_SCRIPT),
        ("script.py", "#!/usr/bin/env python3\n"),
    ];
    for (name, text) in cases {
        let result = run_hook(&write_file(&dir, name, text), None);
        assert_eq!(result.stdout, "", "{name}");
    }
}

#[test]
fn missing_file_and_bad_payload_exit_quietly() {
    let dir = scratch_dir("quiet");
    let missing = run_hook(&dir.join("nope.sh"), None);
    assert_eq!((missing.code, missing.stdout.as_str()), (Some(0), ""));
    let cases = ["not json", "", "[]", "{}", r#"{"tool_input": {"file_path": 3}}"#, r#"{"tool_input": {"file_path": ""}}"#];
    for payload in cases {
        let result = run_with_stdin(payload, None);
        assert_eq!((result.code, result.stdout.as_str()), (Some(0), ""), "{payload}");
    }
}

#[test]
fn missing_shellcheck_exits_quietly() {
    let dir = scratch_dir("noshellcheck");
    let script = write_file(&dir, "bad.sh", BAD_SCRIPT);
    let empty_bin = dir.join("bin");
    fs::create_dir_all(&empty_bin).expect("create bin");
    let result = run_hook(&script, Some(&empty_bin));
    assert_eq!((result.code, result.stdout.as_str()), (Some(0), ""));
}

#[test]
fn js_ts_files_print_nothing_even_without_biome() {
    let dir = scratch_dir("biome");
    let empty_bin = dir.join("bin");
    fs::create_dir_all(&empty_bin).expect("create bin");
    for name in ["a.ts", "a.tsx", "a.js", "a.jsx", "a.mjs", "a.cjs"] {
        let result = run_hook(&write_file(&dir, name, "const  x=1\n"), Some(&empty_bin));
        assert_eq!((result.code, result.stdout.as_str()), (Some(0), ""), "{name}");
    }
}

#[test]
fn biome_formats_ts_in_place() {
    if !tool_available("biome") {
        return;
    }
    let dir = scratch_dir("biomefmt");
    let file = write_file(&dir, "a.ts", "const   x  =  1\n");
    let result = run_hook(&file, None);
    assert_eq!(result.stdout, "");
    assert_ne!(fs::read_to_string(&file).expect("read"), "const   x  =  1\n");
}
