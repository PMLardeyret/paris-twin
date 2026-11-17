#!/usr/bin/env bash
# PreToolUse (Bash|PowerShell) : bloque les commandes dangereuses, coûteuses, ou qui écrivent dans un fichier verrouillé.
# Risque résiduel accepté : un script Python qui écrit ces fichiers depuis son propre code.
set -uo pipefail
here=$(dirname "$0"); . "$here/_lib.sh"
input=$(cat)
raw=$(hook_field "$input" command) || { echo "BLOQUÉ par guard-bash : commande illisible. Préviens PM." >&2; exit 2; }
cmd=$(norm "$raw")
block() { echo "BLOQUÉ par guard-bash : $1. Demande à PM." >&2; exit 2; }
# 1. Recherche sur tout le disque (règle 9)
if printf '%s' "$cmd" | grep -Eq '(^|[;&| ])(find|du|ls -r|tree)[^;&|]* (/|/c|/mnt|c:|c:/|~)( |$)'; then block "recherche sur tout le disque interdite (règle 9)"; fi
if printf '%s' "$cmd" | grep -Eq '(get-childitem|gci|dir)[^;&|]*(c:/?|\$home|~)( |$|-)' && printf '%s' "$cmd" | grep -Eq '(-recurse|-r( |$)|/s( |$))'; then block "recherche récursive sur tout le disque interdite (règle 9)"; fi
# 2. Destructions hors du dépôt et git destructif
if printf '%s' "$cmd" | grep -Eq 'rm +-[a-z]*r[a-z]* +(/|~|\.\.|c:)|remove-item[^;&|]*(c:/|\$home|~)[^;&|]*-recurse'; then block "suppression récursive hors du dépôt"; fi
if printf '%s' "$cmd" | grep -Eq 'git +(push[^;&|]*( -f( |$)|--force( |$)| \+)|reset +--hard|clean +-[a-z]*f)'; then block "commande git destructive"; fi
# 3. Écriture dans un fichier verrouillé (commande qui mentionne un chemin verrouillé ET un verbe d'écriture)
if printf '%s' "$cmd" | grep -Eq "($LOCKED_RE)"; then
  if printf '%s' "$cmd" | grep -Eq '>|(^|[^a-z])(tee|cp|mv|rm|install|truncate|dd|touch|ln)( |$)|sed +-i|perl +-[a-z]*i|set-content|add-content|out-file|copy-item|move-item|remove-item|rename-item|new-item|clear-content|git +(checkout|restore|apply|rm|mv|stash|reset)|open\(|write|\.to_|dump\('; then
    block "écriture dans un fichier verrouillé (params, splits, relevés terrain ou configuration Claude)"
  fi
fi
exit 0
