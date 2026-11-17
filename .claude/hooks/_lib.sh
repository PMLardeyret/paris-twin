#!/usr/bin/env bash
# Bibliothèque commune des hooks. Extrait un champ de tool_input du JSON reçu sur stdin.
# Windows : « python3 » peut être l'alias du Microsoft Store (ne fait rien) ; on essaie python3, python, py.
# -X utf8 : évite le plantage en cp1252 sur les caractères non latins.
# Si l'extraction échoue, on renvoie 1 et le hook appelant bloque (fail closed).
hook_field() { # $1 = JSON, $2 = clé dans tool_input
  local json="$1" key="$2" py out
  for py in python3 python py; do
    command -v "$py" >/dev/null 2>&1 || continue
    out=$(printf '%s' "$json" | "$py" -X utf8 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("tool_input",{}).get(sys.argv[1],""))' "$key" 2>/dev/null) && { printf '%s' "$out"; return 0; }
  done
  # Repli sans Python : seulement si la valeur ne contient pas de guillemet échappé
  out=$(printf '%s' "$json" | grep -o "\"$key\"[[:space:]]*:[[:space:]]*\"[^\"]*\"" | head -1 | sed -E "s/.*:[[:space:]]*\"(.*)\"/\1/")
  if [ -n "$out" ] && ! printf '%s' "$json" | grep -q '\\"'; then printf '%s' "$out"; return 0; fi
  return 1
}
# Normalise un chemin ou une commande : antislashs → /, minuscules, // et /./ supprimés
norm() { printf '%s' "$1" | tr '\\' '/' | tr '[:upper:]' '[:lower:]' | sed -E 's#/\./#/#g; s#/+#/#g'; }
# Motif des chemins verrouillés (après norm)
LOCKED_RE='data/params\.toml|data/splits\.json|data/field/|\.claude/settings[^/ ]*\.json|\.claude/(hooks|agents|skills|rules|commands)/|\.mcp\.json'
