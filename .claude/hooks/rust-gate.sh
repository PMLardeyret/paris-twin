#!/usr/bin/env bash
# PostToolUse (Edit|Write|MultiEdit) : après toute modification dans engine/, clippy + tests.
set -uo pipefail
here=$(dirname "$0"); . "$here/_lib.sh"
input=$(cat)
path=$(hook_field "$input" file_path) || exit 0
path=${path//\\//}; path=$(printf "%s" "$path" | tr -s "/")
case "$path" in
  *engine/*.rs|*engine/Cargo.toml)
    root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
    cd "$root/engine" 2>/dev/null || exit 0
    log=$(mktemp); status=0
    cargo clippy -q --all-targets -- -D warnings >"$log" 2>&1 || status=$?
    [ $status -eq 0 ] && { cargo test -q >>"$log" 2>&1 || status=$?; }
    if [ $status -ne 0 ]; then
      echo "rust-gate : clippy ou cargo test ÉCHOUE après modification de $path. Corrige avant de continuer :" >&2
      tail -n 40 "$log" >&2; rm -f "$log"; exit 2
    fi
    rm -f "$log"; echo "rust-gate : clippy et tests verts." ;;
esac
exit 0
