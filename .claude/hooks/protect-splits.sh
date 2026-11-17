#!/usr/bin/env bash
# PreToolUse (Edit|Write|MultiEdit|NotebookEdit) : fichiers verrouillés, modifiables par PM seul.
set -uo pipefail
here=$(dirname "$0"); . "$here/_lib.sh"
input=$(cat)
if ! raw=$(hook_field "$input" file_path) && ! raw=$(hook_field "$input" notebook_path); then
  echo "BLOQUÉ par protect-splits : chemin du fichier illisible (Python introuvable ?). Préviens PM." >&2
  exit 2
fi
[ -z "$raw" ] && raw=$(hook_field "$input" notebook_path || true)
path=$(norm "$raw")
if printf '%s' "$path" | grep -Eq "($LOCKED_RE)"; then
  echo "BLOQUÉ par protect-splits : $raw est verrouillé (splits, params sourcés, relevés terrain ou configuration Claude). Demande à PM de le modifier lui-même." >&2
  exit 2
fi
exit 0
