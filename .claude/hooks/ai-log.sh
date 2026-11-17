#!/usr/bin/env bash
# Stop hook : à la fin de chaque session, ajoute une ligne horodatée à docs/AI_LOG.md
# (exigence EDHEC : déclaration de tout usage de l'IA, code compris).
set -uo pipefail
root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
log="$root/docs/AI_LOG.md"
[ -f "$log" ] || exit 0
branch=$(git -C "$root" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "-")
last=$(git -C "$root" log -1 --pretty=%s 2>/dev/null || echo "(pas de commit)")
printf '| %s | Claude Code | session (%s) — dernier commit : %s | à compléter par PM |\n' "$(date +%F)" "$branch" "$last" >> "$log"
exit 0
