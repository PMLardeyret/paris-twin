# M4 — Demande V1.7 provisoire (sens aller/retour + couche interne), v1

Étiquette : **demande V1.7 provisoire**. Non contaminée : le fichier de splits (SHA 3d002526…9af, 62 jours, 493 stations `usable` de calage) n'est lu que via `splits_guard` (`restrict_days`, `restrict_stations`) ; aucun jour ni station tenu à l'écart lu (test `test_observe_horaire_n_utilise_que_stations_et_jours_fournis`). Sans fichier de splits le script étiquette « CONTAMINEE ». Données seules, aucun run moteur. V1.6 intacte (`demand/provisional.parquet`).

Script `tools/m4_demande_v17.py` (commande : `uv run --project pipeline python tools/m4_demande_v17.py`, code 0, ~50 s), test `tests/test_m4_demande_v17.py` (10 ok, couverture du script 96 %), JSON `results/M4/M4_demande_v1.7.json` (local). Graine 20261118 (celle de V1.6).
Fichiers (`demand/`, ignorés par git, SHA-256) : `provisional_v1.7_mobpro.parquet` 02a8bd9c…c7 (1 136 936 trajets), `provisional_v1.7_interne.parquet` 5e663d3d…471 (447 145), `provisional_v1.7.parquet` 39de0b82…2b (1 584 081 ; V1.6 : 1 407 740). Colonne `source` : `m4_v1.7_mobpro_aller` / `_retour` / `m4_v1.7_interne_paris`.

## a) Sens
Aller = domicile → travail (MOBPRO RP2023 voiture, `COMMUNE` → `DCLT`, IPONDI), retour = trajet inverse. Marges dirigées (au lieu de `ext_in + out_` des l. 384-387 de `demand_provisional.py`) : aller, porte → arrondissement de travail pour 204 130 entrants, arrondissement de résidence → porte pour 51 103 sortants ; retour : sens inverse. Gravité (β = 0,2851/min, identique à V1.6 : structure OD non touchée) par sens. Chaque sens suit le profil horaire de la Ville (moyenne inter-stations des débits horaires moyens, 62 jours de calage, 493 stations) restreint à sa plage et renormalisé.

## b) Couche interne et recalage des navetteurs
Couche interne Paris séparée (fichier propre), calée avec le facteur navetteurs par moindres carrés non négatifs sur les totaux journaliers de **93 stations** : calage, `usable`, hors périphérique et autoroutes, toutes arêtes à ≥ 3 000 m de toute porte, jours de calage. Affectation tout-ou-rien à vide (25 % des trajets, comme V1.6), charge moyenne des arêtes de la station.
- **f_nav = 1,93** par trajet MOBPRO et par sens (IC 95 % bootstrap sur stations, 500 tirages : 1,10-2,30) ; V1.6 : 2,388 sur l'ensemble.
- **Couche interne = 447 392 trajets/jour** (f_int × 100 000 ; IC : 157 000-887 000), soit 28 % de la demande.
- r stations 0,60 ; somme prédite 878 465 contre 1 083 260 observés (−19 %, moindres carrés non pondérés). **Les deux facteurs sont mal séparés** : corrélation des colonnes 0,73, 93 stations. Le résultat « taille de la couche » est donc indicatif.

### Hypothèses (numérotées)
1. Un aller et un retour par navetteur et par jour (`TRIPS_PER_WORKER = 2` de V1.6, choix de travail, SOURCE A VERIFIER). eqasim (G6) remplacerait par des chaînes d'activités.
2. Profil horaire unique de la Ville, pour tous les axes et tous les motifs (comptages 2025, mardi-jeudi hors fériés et vacances, jours et stations de calage). eqasim : heures de départ par motif (EMP/ENTD).
3. Coupure à 12 h : aller = départs avant 12 h, retour = départs à partir de 12 h. Choix de travail, SOURCE A VERIFIER (aucun retour le matin, aucun aller l'après-midi). eqasim : horaires individuels.
4. Poids des portes = voies des accès (V1.6 inchangé), un seul poids origine et un seul poids destination par porte pour les deux sens. Pas de comptage par sens aux portes (non trouvé). eqasim : externes par porte.
5. Couche interne : origines et destinations ∝ (résidents + emplois voiture MOBPRO)/2 par arrondissement, même décroissance exp(−β t), profil de la Ville sur 24 h, non directionnel. Aucune source pour la répartition livraisons / taxis-VTC / autres motifs : **non séparés** (une seule couche, classe `car`). Les compositions du trafic (data.gouv) et le comptage multimodal permettraient de la découper. eqasim : déplacements non domicile-travail.
6. Ajustement : stations ≥ 3 000 m des portes (rayon repris de `tools/h11_demande.py`, choix de travail), affectation à vide sans congestion, moindres carrés non négatifs non pondérés sur le total journalier, unité de la couche = 100 000 trajets/jour (normalisation, pas un résultat).
7. f_nav s'applique aussi aux échanges (portes) : l'ajustement ne porte que sur des stations intra-muros éloignées, jamais sur les portes.
8. Aucun transit (portes → portes), comme V1.6.
9. « Hors vidange » : la comparaison horaire est une affectation statique par heure de départ, sans simulation donc sans vidange ; à refaire avec le moteur.
Remplacés par eqasim (G6) : 1, 2, 3, 5 et la partie externe de 4 et 7 ; 6 resterait (recalage borné par les comptages, jamais de la structure OD).

## c) Transit et périphérique (chiffré, rien corrigé)
- Transit V1.7 : **0 trajet** (marges portes → portes à zéro, comme V1.6) ; V1.6 idem.
- Comptages du périphérique dans les données de la Ville : **290 stations permanentes** (669 lignes) ont leur candidat d'appariement sur une arête `peripherique`, toutes `ambiguous`, **0 `matched`, 0 `usable`, 0 `observe` exploitable** (`sensor_edges_v2`). Aucune n'est dans les 493 stations de calage (le split porte sur les stations `usable`) : aucun débit du périphérique n'a été lu. Donc impossible de chiffrer le transit par les comptages en l'état.
- Source de repli non trouvée : enquête cordon DRIEAT, DIRIF (H11 v1).
- **Proposition** (non appliquée) : (i) lever les ambiguïtés des 290 stations du périphérique (sens, tronçon ; hors de mon périmètre, autre agent sur le matching) ; (ii) PM décide s'il les verse dans les plis de stations lors d'une révision du split ; (iii) transit = matrice porte → porte par gravité (poids des portes), taille calée sur le débit du périphérique moins entrées/sorties passant par le tronçon ; (iv) vérifier avec le cordon DRIEAT.

## d) Avant / après (départs entre h et h+1)
| | V1.6 8 h | V1.7 8 h | V1.6 18 h | V1.7 18 h |
|---|---|---|---|---|
| internes | 10 780 | 37 052 (dont couche 25 703) | 10 935 | 33 041 (dont couche 25 851) |
| échange | 69 436 | 73 302 | 70 538 | 46 374 |
| transit | 0 | 0 | 0 | 0 |
| entrants (origine = porte) | 34 727 | 58 617 | 35 271 | 9 279 |
| sortants (destination = porte) | 34 709 | 14 685 | 35 267 | 37 095 |
| entrants / sortants | 1,00 | 3,99 | 1,00 | 0,25 |
| total | 80 216 | 110 354 | 81 473 | 79 415 |

Somme horaire demande (affectation tout-ou-rien, heure de départ) contre observé (moyenne des jours de calage), écart relatif :
| Stations | V1.6 jour | V1.7 jour | V1.6 8 h | V1.7 8 h | V1.6 18 h | V1.7 18 h |
|---|---|---|---|---|---|---|
| calage, 493 stations | +4,7 % | **+16,3 %** | +3,8 % | **+45,1 %** | +4,6 % | −1,8 % |
| calage éloignées des portes (93) | −38,6 % | −19,2 % | −37,3 % | −1,1 % | −35,3 % | −25,5 % |
(Observé : 4 406 740 veh/jour sur les 493 stations, 1 083 260 sur les 93.)

## Anomalies et limites
- **V1.7 dégrade l'accord global à 8 h (+45 %)** alors que les 93 stations éloignées sont bien calées à 8 h (−1 %) : les entrants (58 617 à 8 h, 3,99 pour 1) chargent les stations proches des portes. Cause probable : avec f_nav = 1,93 et un aller concentré avant 12 h, la pointe d'entrée est plus forte qu'aucune donnée de sens ne le confirme (pas de comptage par sens aux portes). À arbitrer par PM avant le run (par exemple f_nav calé sur toutes les stations, ou coupure différente).
- Le soir et l'après-midi les stations éloignées sont sous-prédites de 25-27 % (13 h −27 %, 18 h −26 %) : le retour est plus étalé que la couche interne n'en compense.
- Écarts de portes (poids voies, portes sans entrée ou sans sortie) inchangés par rapport à V1.6 : non traités.
- Stations de calage : 493 `usable` (réf. `sensor_edges_v2`), pas les 869 de V1.6 (non filtré par K3 et sans split).

## À vérifier à la main par PM
Choix de la coupure à 12 h (hyp. 3) ; acceptation d'un f_nav à 1,93 (IC 1,10-2,30) ; taille de la couche interne (IC large) ; décision sur les 290 stations du périphérique ; remplacement par eqasim (G6).
