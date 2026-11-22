# N4a : vetting de eclipse-sumo (PyPI), 2026-11-22

**Verdict : OK avec réserve.** Installé dans un venv neuf hors dépôt, hashes vérifiés. Décision PM requise pour la réserve « provenance » (voir plus bas).

## Versions et empreintes
| Paquet | Version | Publiée | Wheel (win_amd64) | SHA-256 (= registre) |
|---|---|---|---|---|
| eclipse-sumo | 1.28.0 | 2026-10-08 (45 j) | eclipse_sumo-1.28.0-py3-none-win_amd64.whl, 158 Mo | c8c898237d0a98f7f87ae762195a62114baca7b54394a430a06bbfc166145aa8 |
| sumo-data (dépendance directe, seule) | 1.28.0 | 2026-10-08 | sumo_data-1.28.0-py3-none-win_amd64.whl, 116 Mo | 48120c1b0174fe7af69a5711d936fc4d3b6d41f28e48326602d7d6d6b6efcc42 |

Pas de sdist : aucun script de build n'est exécuté à l'installation. Licence (métadonnées) : EPL-2.0 OR GPL-2.0-or-later.

## Étapes du skill
1. **Identité** : nom exact ; homepage sumo.dlr.de (DLR) ; dépôt github.com/eclipse-sumo/sumo lié au registre ; tag `v1_28_0` présent dans ce dépôt (objet annoté). Champ auteur vide sur PyPI.
2. **Santé** : 26 versions depuis 2020 ; version âgée de 45 j (règle des 2 semaines respectée).
3. **Code à l'installation** : aucun `.pth` ; 12 console scripts pointant vers `sumo/__init__.py` (54 lignes lues : pas de réseau, lance `bin/*.exe`). `sumo/bin/sumo-setup-user.bat` n'est pas exécuté par pip, mais écrirait dans HKCU (PATH, SUMO_HOME, associations) si lancé à la main : ne pas le lancer.
4. **Réseau et fichiers** : `sumo/tools/` (619 .py, outils SUMO) contient `subprocess`, `urllib.request`, `requests.get`, `eval(`, `base64` ; non importés par le paquet, donc pas exécutés à l'installation ni au chargement. À relire si N4b les appelle. `sumo-data` : 0 .py ; motifs = URLs de schémas PROJ.
5. **Vulnérabilités** : `pip-audit 2.10.1` (version déjà validée au lot V1.0) sur les deux paquets épinglés : « No known vulnerabilities found », code de sortie 0.
6. **Moindre privilège** : sans objet (outil de calcul, pas de jeton ni de serveur).

## Réserves
- **Binaires non lus** : 35 `.exe` et 168 `.dll` (SUMO, GDAL, PROJ). Confiance fondée sur l'éditeur, le tag officiel et le hash, comme pour les wheels compilées du lot V1.0.
- **Provenance non prouvée** : aucune attestation PyPI (HTTP 404 sur `/integrity/.../provenance`). Rien ne lie le wheel au tag `v1_28_0` de façon vérifiable.
- **Non vettés, non installés** : `traci`, `libsumo`, `sumolib` (paquets séparés, mêmes versions 1.28.0). À vetter avant N4b s'ils sont utilisés.

## Installation et preuves
- Venv : `C:\Users\pierr\sumo-env` (Python 3.11.9), hors dépôt.
- `python -I -m pip install --require-hashes --only-binary=:all: -r reqs.txt` : « Successfully installed eclipse-sumo-1.28.0 sumo-data-1.28.0 », code 0.
- `sumo\bin\netconvert.exe --version` : « Eclipse SUMO netconvert 1.28.0 », code 0.
- `sumo\bin\sumo.exe --version` : « Eclipse SUMO sumo 1.28.0 », code 0.
- `Scripts\netconvert.exe --version` (script console) : 1.28.0, code 0.
- Le seul `.pth` présent (`distutils-precedence.pth`) vient du module setuptools du venv, pas de SUMO.

## Risques
Un binaire compilé malveillant ou un build hors tag ne serait pas détecté par cette lecture. Le venv exécute les binaires SUMO dès qu'on les lance (N4b).

## Retour arrière
`Remove-Item -Recurse -Force C:\Users\pierr\sumo-env` (supprime tout). Aucun fichier du dépôt n'est touché hors `docs/reports/N4a_vetting_sumo_v1.md` et `docs/DEPENDENCIES.md`.

## Non touché (interdits)
`pyproject.toml`, `uv.lock`, moteur Rust, `data/`, `.claude/`. Aucune simulation lancée.

## Décision attendue de PM
Accepter la réserve « provenance non prouvée » (cas identique aux wheels compilées acceptées au lot V1.0), ou exiger une autre source vérifiable avant N4b.
