#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ssh_dir="${1:-$HOME/.ssh}"
config="$ssh_dir/config"
script="$ssh_dir/jonas_agent_block.py"
marker="Match final user root exec \"/usr/bin/python3 -I '$script' '%h'\""

install -m 700 "$source_dir/jonas_agent_block.py" "$script"
touch "$config"
if grep -qF "$marker" "$config"; then
  echo "Already installed in $config"
  exit 0
fi

backup="$config.before-jonas-block"
cp -p "$config" "$backup"
new="$(mktemp "$ssh_dir/config.XXXXXX")"
block() {
  printf '%s\n' "$1"
  printf '%s\n' "  ProxyCommand /bin/sh -c 'echo \"Refused: agents never SSH to Jonas as root. Use the Manta tools, or ask Kevin.\" >&2; exit 1'"
  printf '%s\n' "  ControlPath none"
  printf '%s\n' "  ControlMaster no"
}
{
  block "${marker/Match final/Match}"
  block "$marker"
  printf '%s\n\n' "Match all"
  cat "$backup"
} > "$new"
cat "$new" > "$config"
rm "$new"
echo "Installed. Undo: cp $backup $config"
