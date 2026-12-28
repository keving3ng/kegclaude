#!/usr/bin/env bash
# Prove which instruction sections a fresh ~/code Claude session actually receives.
#
# Runs ONE headless `claude -p` call in ~/code, asks the model to list the exact H2 headings of each
# loaded instruction file, saves the raw answer as a dated proof file, and compares it with
# scripts/expected_headings.txt. Exits 1 and names the file for every expected heading that is missing.
#
#   scripts/verify_session_load.sh                    one model call, then compare
#   scripts/verify_session_load.sh --from-file FILE   compare a saved answer, no model call
#
# Environment: CLAUDE_BIN (default claude), MODEL (default haiku), CODE_DIR (default ~/code),
# PROOF_DIR (default ${TMPDIR:-/tmp}/verify_session_load).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EXPECTED_FILE="${EXPECTED_FILE:-$SCRIPT_DIR/expected_headings.txt}"
CLAUDE_BIN="${CLAUDE_BIN:-claude}"
MODEL="${MODEL:-haiku}"
CODE_DIR="${CODE_DIR:-$HOME/code}"
PROOF_DIR="${PROOF_DIR:-${TMPDIR:-/tmp}/verify_session_load}"

PROMPT='Do not use tools. Look only at the instruction files already loaded into your context (CLAUDE.md and the files it imports, and the ~/code workspace router). For each file print one line per level-2 heading, exactly as written, in the form: <file basename>|## <heading>. Do not guess or list headings you cannot see. After the list print one line: TOKENS_FIRST_CALL=<number> only if you know it, otherwise TOKENS_FIRST_CALL=unknown. Output nothing else.'

answer_from_model() {
  mkdir -p "$PROOF_DIR"
  local stamp raw_file
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  raw_file="$PROOF_DIR/session-load-$stamp.json"
  if ! (cd "$CODE_DIR" && "$CLAUDE_BIN" -p "$PROMPT" --model "$MODEL" --output-format json \
    --max-turns 1 --tools "" --no-session-persistence) >"$raw_file" ||
    ! jq -es '.[0] | .is_error != true and (.result | type == "string")' "$raw_file" >/dev/null; then
    echo "FAIL: the model call failed, so no heading was checked. See $raw_file" >&2
    return 2
  fi
  local answer_file="$PROOF_DIR/session-load-$stamp.answer.txt"
  jq -r '.result' "$raw_file" >"$answer_file"
  local tokens
  tokens="$(jq -r '(.usage.input_tokens // 0) + (.usage.cache_creation_input_tokens // 0) + (.usage.cache_read_input_tokens // 0)' "$raw_file")"
  echo "proof: $raw_file" >&2
  echo "first-call input tokens (input + cache create + cache read, from usage): $tokens" >&2
  echo "$answer_file"
}

# ~/code/CLAUDE.md and ~/code/AGENTS.md are symlinks to ~/code/wiki/workspace-router.md, and a session names the
# file it loaded by the link. Accept either name for the router's headings.
heading_is_listed() {
  local answer_file="$1" file="$2" heading="$3"
  if [ "$file" = "workspace-router.md" ]; then
    grep -Fxq -e "workspace-router.md|$heading" -e "CLAUDE.md|$heading" -e "AGENTS.md|$heading" "$answer_file"
  else
    grep -Fxq "$file|$heading" "$answer_file"
  fi
}

compare_with_expected() {
  local answer_file="$1" missing=0 file heading
  if [ ! -r "$answer_file" ]; then
    echo "FAIL: cannot read the answer file: $answer_file" >&2
    return 2
  fi
  while IFS='|' read -r file heading; do
    case "$file" in '' | '#'*) continue ;; esac
    if ! heading_is_listed "$answer_file" "$file" "$heading"; then
      echo "MISSING in $file: $heading" >&2
      missing=$((missing + 1))
    fi
  done <"$EXPECTED_FILE"
  if [ "$missing" -gt 0 ]; then
    echo "FAIL: $missing expected heading(s) are not loaded by a fresh session in $CODE_DIR." >&2
    echo "Fix: if the file on origin has them, Kevin reviews and pulls ~/code/kegclaude (do not pull for him); otherwise correct scripts/expected_headings.txt." >&2
    return 1
  fi
  echo "OK: every expected heading is loaded."
}

main() {
  local answer_file
  if [ "${1:-}" = "--from-file" ]; then
    answer_file="${2:?usage: verify_session_load.sh --from-file FILE}"
  else
    answer_file="$(answer_from_model)"
  fi
  compare_with_expected "$answer_file"
}

main "$@"
