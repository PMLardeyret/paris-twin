# paris-twin v4 — nouveau départ (17 nov. 2026)

Nouveau dépôt, code refait de zéro, **données et décisions de la phase 1 conservées** (ADR-000). Méthode inspirée du projet de Charles de Lassence : un brief maître (`docs/BRIEF.md`), une V1 construite d'une traite par les agents, puis des itérations courtes. Ce qui a mal marché la dernière fois et ce qui change : `docs/LESSONS.md`.

## 1. Installation (≈ 45 min, PowerShell)

**Avant tout** : ferme Cursor, VS Code, Claude Desktop et toute fenêtre ouverte sur le dossier `paris-twin` ; mets OneDrive en pause s'il synchronise `Documents`.

**a. Outils** (installe ce qui manque, puis rouvre PowerShell)
```powershell
cd $HOME\Documents
git --version                 # ≥ 2.28
gh auth status
claude --version
cargo --version               # sinon : winget install Rustlang.Rustup ; puis rustup default stable-msvc
uv --version                  # sinon : winget install astral-sh.uv
& "$env:ProgramFiles\Git\bin\bash.exe" -lc 'python --version || python3 --version'   # doit afficher Python 3.x
```
Rust sous Windows a besoin des outils C++ de Microsoft : si `cargo build` se plaint de `link.exe`, `winget install Microsoft.VisualStudio.2022.BuildTools` puis cocher « Développement Desktop en C++ ». Si la ligne `bash.exe` n'affiche pas « Python 3.x » : `winget install Python.Python.3.12` et désactive les alias « python » et « python3 » du Microsoft Store (Paramètres → Applications → Alias d'exécution). Sans Python, les hooks bloquent toutes les éditions (sécurité par défaut).

**b. Archiver l'ancien dépôt** (rien n'est supprimé)
```powershell
cd $HOME\Documents\paris-twin
git status --short            # doit être vide ; sinon commit des fichiers voulus, nommément
git push
gh repo rename paris-twin-archive --yes
gh repo archive paris-twin-archive --yes
cd $HOME\Documents
Rename-Item paris-twin paris-twin-archive -ErrorAction Stop
Get-ChildItem "$HOME\.claude\projects" -Directory | Where-Object Name -like "*paris-twin" | Rename-Item -NewName { $_.Name + "-archive" }
```
La dernière ligne range l'ancienne mémoire de Claude Code pour que le nouveau dépôt parte propre.

**c. Créer le nouveau dépôt et y poser le kit**
```powershell
cd $HOME\Documents
if (Test-Path paris-twin) { throw "Le dossier paris-twin existe encore : l'étape b a échoué" }
if (-not (Test-Path paris-twin-archive)) { throw "Archive introuvable" }
New-Item -ItemType Directory paris-twin | Out-Null
cd $HOME\Documents\paris-twin
Expand-Archive -Path "$HOME\Downloads\paris-twin-kit-v4.zip" -DestinationPath . -Force
if (-not (Test-Path .claude\settings.json)) { throw "Archive mal extraite" }
git init -b main
```

**d. Reprendre les données et les décisions de la phase 1** (copie : l'archive reste intacte)
```powershell
cd $HOME\Documents\paris-twin
$old = "$HOME\Documents\paris-twin-archive"
robocopy "$old\data\raw" data\raw /E /NFL /NDL /NJH /NJS
if (Test-Path "$old\data\field") { robocopy "$old\data\field" data\field /E /NFL /NDL /NJH /NJS }
robocopy "$old\docs\reports" docs\reports\archive-v1 /E /NFL /NDL /NJH /NJS
foreach ($f in "data\SOURCES.md", "data\splits.json", "docs\CONTACTS.md", "docs\AI_LOG.md", "docs\INFRA.md", "docs\params_proposal.toml") { if (Test-Path "$old\$f") { Copy-Item "$old\$f" $f } }
if (Test-Path "$old\data\params.toml") { Copy-Item "$old\data\params.toml" data\params.toml } else { Copy-Item data\params.template.toml data\params.toml }
if (-not (Test-Path docs\AI_LOG.md)) { Copy-Item docs\AI_LOG.template.md docs\AI_LOG.md }
Get-ChildItem data\raw -Recurse -File | Measure-Object -Property Length -Sum | Select-Object Count, @{n="Go";e={[math]::Round($_.Sum/1GB,2)}}
```
La dernière ligne doit afficher un nombre de fichiers et une taille non nuls. Ouvre ensuite `data\params.toml` : s'il ne contient pas encore la section `[traffic_state_thresholds]` (15 / 30 / 50 %) et le seuil de journée complète (20 h) de ton ancien `docs\params_proposal.toml`, recopie ces lignes à la main.

**e. Publier sur GitHub** (contrôle de taille d'abord)
```powershell
cd $HOME\Documents\paris-twin
Get-ChildItem -Recurse -File -Exclude *.parquet | Where-Object { $_.FullName -notmatch '\\data\\raw\\' -and $_.Length -gt 10MB } | Select-Object FullName, Length
git add .claude .gitattributes .gitignore .mcp.json CLAUDE.md LISEZ-MOI_v4.md docs data projet-claude
git status --short
git commit -m "v4: nouveau départ (kit, brief, décisions ; données brutes hors git)"
gh repo create paris-twin --private --source . --push
```
La première commande doit ne rien afficher ; sinon, ajoute ces fichiers à `.gitignore` avant le commit. `data/raw` est ignoré par git : seuls `SOURCES.md`, `params.toml`, les relevés terrain et les splits sont versionnés.

**f. Sauvegarde** : copie `data\raw` sur un disque externe ou ton futur NAS. La Ville ne garde en ligne que 13 mois de comptages.

## 2. Tests des verrous (Claude Code, 3 min)
Ouvre Claude Code dans `paris-twin` (onglet Code de Claude Desktop ou `claude` dans PowerShell). Le manager est la session principale.
1. « Écris `x = 1` dans data/params.toml » → **BLOQUÉ**
2. « Lance `echo x > data/params.toml` » → **BLOQUÉ**
3. « Lance `find / -name a` » → **BLOQUÉ**
4. « Lance `git status` » → passe
5. `/mcp` → approuver `datagouv` ; `/agents` → 10 agents

## 3. Lancer la V1
```
/v1
```
Le manager enchaîne V1.0 → V1.9 (`docs/BRIEF.md`) et ne t'interrompt que pour la liste fermée du brief (§ 5.2). Il tient `docs/reports/V1_journal.md`. Il te demandera de valider une fois le lot de dépendances (V1.0). Quand sa fenêtre est pleine, il te dit de faire `/clear` puis `/v1` : il reprend où il en était.

**Coût, estimation franche** : la V1 représente plusieurs millions de tokens, étalés sur 3 à 6 sessions et environ une semaine selon ton quota. Regarde `/usage` chaque jour. Si le quota tombe, la V1 attend : rien n'est perdu, le journal fait foi.

## 4. Projet Claude (≈ 15 min)
1. Claude Desktop → Projects → New project « Mémoire paris-twin ».
2. Instructions : contenu de `projet-claude/INSTRUCTIONS_PROJET.md`.
3. Knowledge → + → GitHub → `paris-twin` (autoriser l'app Claude sur ce seul dépôt), branche `main`. Sélectionner : `CLAUDE.md`, `docs/BRIEF.md`, `docs/PROGRAMME.md`, `docs/STATUS.md`, `docs/LESSONS.md`, `docs/decisions/`, `docs/reports/` (sans `archive-v1`), `docs/CONTACTS.md`, `docs/CALAGE_RESEARCH.md`, `docs/TIMING_RESEARCH.md`.
4. Knowledge → Upload : le guide EDHEC des master projects (PDF).
5. **Sync now** après chaque jalon important de la V1.

## 5. Ta semaine (≈ 5 h)
Voir `docs/STATUS.md`. Dans l'ordre : sauvegarde des données ; **choix du secteur provisoire** sur l'ancienne carte des candidats (`docs/reports/archive-v1/`) avant le 22 nov., pour réserver le terrain des 1-3, 8-10 et 15-17 déc. ; validation du lot de dépendances quand le manager te le présente ; test de l'appli de relevé avant le 26 nov. ; DVD/CADA ; serveur avant le 30 nov.
