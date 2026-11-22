# N2 v2 : validation adversariale, v1 (validator, 2026-11-22)

VERDICT : SIGNÉ AVEC RÉSERVES (exactitude et honnêteté du rapport ; PAS une validation de N2 v2 comme demande calée : artefact de diagnostic).
Bloquants : aucun.

## Réserves
- R1 Volume d'échange non identifié. Au meilleur score LODO (λ = 10 : 0,742) : k_rep = 0,013, 20/28 k_p à la borne 0,01 (sans source), k_aa = 4,07, k_int = 1,51. La règle retient λ = 10⁵ (k = 0,10, score 0,773 contre seuil 0,779). Le niveau des échanges varie d'un facteur 8 à score égal, borne inférieure active dans le meilleur modèle. À écrire au § d).
- R2 Seul groupe hors ajustement : le « milieu » 1,5-3 km (193 stations) passe de +1,4 % à −14,1 % à 8 h ; de −19,6 % à −16,2 % à 18 h. Dégradation de 15 points à 8 h, signal hors échantillon défavorable (le rapport dit seulement « en limite »).
- R3 Ampleur incomplète : échanges ÷ 10 (1 033 k → 103 k entrants + sortants), navettes internes × 4 (160 321 → 646 684), demande interne totale 669 k → 1 313 k trajets/jour (× 1,96). À ajouter au § c).
- R4 Pré-enregistrement de λ non prouvable (règle, grille — trou entre 10³ et 10⁵ — et résultats dans des fichiers non commités, même session) ; règle non monotone (10³ échoue à 0,788, 10⁵ passe) ; LODO final au λ choisi par LODO, sans validation croisée imbriquée.
- R5 Variante `--sans-aa` : écarts cités (+0,2 / +2,8 / −2,1 / −2,3 %) issus du modèle linéaire, pas de trajets régénérés ; tous les k_p et k_rep sont à 0,01. À étiqueter.
- R6 Constantes de travail absentes de params_proposal [n2_v2] : W_SOMME = 50, échelle 0,3·√(O·médiane), grille des λ, point de départ 0,4, tolérance 5 %, max_nfev = 300.
- R7 « L'affectation tout-ou-rien concentre la charge près des portes » : hypothèse non testée.
- R8 `ruff format --check` (config projet) échoue sur n2_echange_portes_v2.py, test_n2_echange_portes_v2.py, m4_demande_v17.py (m4 déjà non conforme au commit 3a5c6d0). « ruff propre » vrai pour `ruff check` seulement.
- R9 (préexistant M4) : prévision par station = moyenne des charges de ses arêtes (1 383 arêtes / 489 stations, ~2,8 par station) : convention à justifier au chapitre méthode.

## Vérifié par le validator
- SHA intacts : V1.7 `8f18e323…0c16`, N2 v1 `f275b2d9…5f78`, N2 v2 `7397d751…4954` (mobpro `03f2890d…a46`, interne `58596ae4…ec9`).
- Relance complète (2 min 09 s) : trois parquets identiques au bit près ; λ, k_rep, k_aa, k_int, LODO identiques.
- Écarts recalculés par une méthode d'affectation différente : N2 v2 près −2,72 / +1,20 %, loin +3,09 / −2,31 %, milieu −14,07 / −16,21 % ; V1.7 près +140,94 / +60,21 %, loin −8,33 / −10,02 %, milieu +1,42 / −19,64 % (effectifs 203 / 93 / 193).
- Fuites : 62 dates lues par splits_guard (hash `3d002526`), 0 hors calage, 0 station hors calage ; plis tenus non lus directement (hook).
- LODO réel (porte retirée → k_rep, ses stations hors ajustement et hors sommes de groupe) ; validation par porte 37,98 / 39,30 %, 3 portes aux deux heures ; k = 1 : 150,8 / 100,5 %.
- Plancher 0,2 absent (LB_K = 0,01). pytest 268 verts ; `ruff check` propre.

## Questions d'un jury
Que mesure-t-on en calant trois paramètres sur deux sommes horaires ? Pourquoi ne pas fixer l'échange sur le cordon avant tout calage ? Pourquoi 0,10 plutôt que 0,013 ? En quoi la zone non ajustée qui se dégrade de 15 points est-elle un progrès ? Quelle source rend plausibles des entrées ÷ 10 et une demande interne × 2 ? Comment prouver que la règle λ précède les scores ? Pourquoi ne pas tester d'abord l'appariement station-arête ?
