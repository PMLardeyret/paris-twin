---
name: dependency-vetting
description: "Procédure obligatoire avant d'installer une dépendance externe (crate, paquet pip/uv/npm, serveur MCP, plugin ou skill Claude, extension, script téléchargé). Vérifie l'absence de porte dérobée et produit un avis pour PM."
---

# Vérification d'une dépendance

PM exige qu'aucune dépendance ne soit installée sans vérification, même depuis un dépôt très populaire. Les incidents 2025-2026 (paquet MCP malveillant postmark-mcp, skills malveillants sur ClawHub, plugins Claude Code piégés via hooks, ver npm Shai-Hulud) montrent que la popularité ne suffit pas.

## Étapes (dans l'ordre, s'arrêter au premier signal rouge)
1. **Identité** : nom exact (typosquatting ?), éditeur officiel ou communautaire, dépôt source lié depuis le registre.
2. **Santé** : version, date de dernière publication, nombre de mainteneurs, téléchargements ; une première version très récente ou un changement de mainteneur récent = prudence.
3. **Code exécuté à l'installation** : `build.rs` (Rust), `setup.py`/hooks de build (Python), scripts `preinstall`/`postinstall` (npm), `hooks/`, `.mcp.json`, `bin/` (plugins Claude). Les lire.
4. **Comportement réseau et fichiers** : rechercher dans le code `curl`, `wget`, `requests.post`, `fetch(`, `eval`, `exec`, `base64`, accès à `~/.ssh`, `.env`, `~/.claude`, `ANTHROPIC_`, `GITHUB_TOKEN`.
5. **Vulnérabilités connues** : `cargo audit`, `pip-audit`, `npm audit` ; pour MCP/skills, `mcp-scan` (version épinglée, via `uvx mcp-scan@<version>`) en complément (pas suffisant seul).
6. **Moindre privilège** : serveurs MCP en lecture seule si possible, jetons à portée minimale, version épinglée (jamais `@latest`, jamais `npx -y`).

## Sortie
Une ligne dans `docs/DEPENDENCIES.md` : nom, version épinglée, usage, vérifications faites, verdict (OK / OK avec réserve / REFUS), date. Au moindre doute : REFUS et question à PM. L'installation elle-même attend l'accord de PM (règle `ask` dans settings.json).
