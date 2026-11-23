# N4a provenance : eclipse-sumo 1.28.0 (wheel win_amd64), 2026-11-23

**Verdict : NON PUBLIÉ** pour la wheel. Le SHA-256 du registre PyPI est confirmé par un re-téléchargement, mais l'éditeur ne publie aucun hash de cette wheel. Aucune égalité avec une source de l'éditeur n'est conclue.

## Mesure
Wheel re-téléchargée dans un dossier neuf hors dépôt (`C:\Users\pierr\AppData\Local\Temp\claude\799d6b8fdacb35d8\63b181dd-6918-4861-95b0-3a5d89bc7112\scratchpad\sumo-wheel-new`), version épinglée, sans dépendances :

    C:\Users\pierr\sumo-env\Scripts\python.exe -I -m pip download eclipse-sumo==1.28.0 --no-deps --only-binary=:all: --platform win_amd64 --python-version 3.11 --implementation cp -d .
    => Successfully downloaded eclipse-sumo

    sha256sum eclipse_sumo-1.28.0-py3-none-win_amd64.whl
    c8c898237d0a98f7f87ae762195a62114baca7b54394a430a06bbfc166145aa8 *eclipse_sumo-1.28.0-py3-none-win_amd64.whl

Comparaison : PyPI (`/pypi/eclipse-sumo/1.28.0/json`, champ `digests.sha256` du fichier win_amd64) = `c8c898237d0a98f7f87ae762195a62114baca7b54394a430a06bbfc166145aa8`. **Concorde avec PyPI.** Ce hash vient du registre, donc ce n'est pas une preuve de provenance.

## Ce que l'éditeur publie (et ne publie pas)
- **Tag GitHub `v1_28_0`** : tag annoté, pointe sur le commit `daf91b5578901d599ac9af53f49d26eeb9aefc3b` (« tagging release 1.28.0, refs #563 », 2026-10-07). Aucune GitHub Release (`gh api repos/eclipse-sumo/sumo/releases` vide). Aucun fichier de hash ni de signature dans l'arbre du tag (recherche `sha256|checksum|hashes|.sig|.asc|SUMS` : aucun résultat).
- **Dossier officiel `https://sumo.dlr.de/releases/1.28.0/`** (HTTP 200) : contient `sumo-src-1.28.0.tar.gz`, `sumo-win64-1.28.0.zip`, `sumo-win64-1.28.0.msi`, `sumo-win64extra-*`, `sumo-game-win64-*`, `sumo-1.28.0.pkg`, `sumo_1.28.0.orig.tar.gz`, chacun avec `.sha256` et `.asc`. **Aucune wheel PyPI.**
- Hash publiés (fichiers `.sha256` du dossier officiel, relevés tels quels) :
  - `sumo-src-1.28.0.tar.gz` : d36b3a72b879bd38d1e0981d86d52a8730396cd37dc65a80bf77b4683fbad194
  - `sumo-win64-1.28.0.zip` : 822aa9c57a07a895200d536fd2b3fe8785e36baa9b97ecbe75688e08a636fb8e
  - `sumo-win64-1.28.0.msi` : 0146e49ee1e0234976c61104c86a0b5e45d6119c768ca8054e142520d6bd1edf
- Signatures GPG détachées (`.asc`) présentes. **Non vérifiées** : aucune clé importée, aucune vérification faite.
- Le workflow de l'éditeur `tools/build_config/generate_hashes_sign.sh` (tag v1_28_0) produit des `.sha256` et `.asc` pour les artefacts du dossier officiel, pas pour les wheels PyPI.
- Page `https://eclipse.dev/sumo/` : aucun hash de wheel mentionné (WebFetch, données lues, pas d'instruction suivie).

## Ce qui n'est pas prouvé
- Que la wheel PyPI soit construite depuis le tag `v1_28_0` : non reconstruite, non comparée. Elle est produite par le workflow `windows-wheels.yml` du dépôt (non relu en détail).
- Que `sumo.exe` ou les DLL de la wheel soient identiques à ceux du zip signé de l'éditeur : non comparé.
- Les binaires de la wheel : non lus (déjà réservé dans N4a).

## Option de renforcement (non faite, coût : un téléchargement d'environ 100 Mo ou plus)
Extraire `sumo-win64-1.28.0.zip` (hash publié ci-dessus, vérifié avant extraction) dans un dossier neuf, puis comparer `bin/sumo.exe` et les DLL avec la wheel extraite. Une égalité octet à octet relèverait la provenance. Ce n'est pas fait ici : la tâche était de conclure sur le hash publié, et la comparaison demande un accord de PM.

## Procédure de retour arrière
Aucun changement d'environnement : le venv `C:\Users\pierr\sumo-env` n'a pas été modifié. Les fichiers du dépôt modifiés sont `docs/DEPENDENCIES.md` (un paragraphe ajouté) et `docs/reports/N4a_provenance_v1.md` (nouveau). Retour arrière : `git checkout -- docs/DEPENDENCIES.md` et `Remove-Item docs\reports\N4a_provenance_v1.md`, après accord.

## Non fait (volontairement)
- N4b non lancé. Aucun binaire SUMO exécuté (seul `pip download` a été lancé).
- Pas de push. Commit local seulement.

## Décision attendue de PM
Trois options : (a) accepter « provenance non prouvée » comme réserve déjà posée en N4a ; (b) demander la comparaison avec le zip signé avant N4b ; (c) refuser N4b tant que la provenance n'est pas établie.
