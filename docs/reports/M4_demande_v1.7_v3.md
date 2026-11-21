# M4 — Demande V1.7 provisoire, v3 (rédaction corrigée après le validator ; v1 et v2 conservés, fichier de demande inchangé)

Étiquette finale : **V1.7 provisoire ; volume 5-11 h = 1,205 × profil par construction ; aller +70 % du total observé près des portes à 8 h, entrants seuls +29 %.** Les comparaisons horaires portent sur **489 stations** (24 heures complètes ; 493 stations de calage `usable`) et sur les 93 stations de l'ajustement ; « 493 » dans les tableaux ci-dessous se lit 489.

Étiquette : **demande V1.7 provisoire**, non contaminée : profils, stations et jours ne passent que par `splits_guard` (SHA splits 3d002526…9af ; 62 jours, 493 stations `usable` de calage). Données seules, aucun run moteur ; V1.6 et les fichiers v1 intacts. Réseau : **`network_paris_v12c_v3`** (par défaut) ; `sensor_edges_v2`. Les edge_id, u, v, longueurs sont identiques à `network_paris` ; seules les voies (poids de placement) changent ; variante réseau de base en sensibilité (effet modéré, ci-dessous).
Script `tools/m4_demande_v17.py` (code 0, 3 m 47 s avec les 5 sensibilités), tests `tests/test_m4_demande_v17.py` (11 ok, couverture 93 %), JSON local `results/M4/M4_demande_v1.7_v2.json`. Fichiers `demand/provisional_v1.7_v2{,_mobpro,_interne}.parquet` : 1 702 541 / 1 193 431 / 509 110 trajets (V1.6 : 1 407 740) ; SHA-256 du fichier complet 8f18e323…c16.

## a) Corrections du sens
- Fenêtres (hypothèse **sans source, SOURCE A VERIFIER**) : aller 5-12 h, retour 12-24 h ; chaque sens suit le profil de la Ville restreint à sa fenêtre. **Aucun départ de navette avant 5 h** (0 sur 123 076 trajets de 0 à 5 h : ils appartiennent à la couche interne). Les 135 966 « allers » de nuit de v1 n'existent plus.
- Total horaire : pour limiter la marche, la couche interne prend le **résidu** `D × profil_Ville − navettes` (D = total fitté), borné à 0. Conséquence : le volume horaire total vaut **1,205 × D×profil de 5 à 11 h** et 1,000 ailleurs, par construction (de 5 h à 12 h les navettes seules dépassent déjà `D × profil` de 101 515 trajets) ; la couche interne y est nulle (5-11 h). Elle compte 509 402 trajets/jour réalisés (nuit et après-midi) contre 407 887 ajustés (+25 %, effet de la coupure du résidu à 0).
- Asymétrie MOBPRO conservée (204 130 entrants / 51 103 sortants) : 8 h 76 818 entrants / 19 228 sortants (3,995 : 1) ; 18 h 9 750 / 38 907 (0,25).

## b) Reformulation et hypothèses
- **f_nav = 2,02 trajets voiture par navetteur MOBPRO et par sens** (point central 2,0238 ; l'IC95 % bootstrap sur stations n'est pas reproductible à l'arrondi près : 1,34-2,44 dans mon run, 1,28-2,44 chez le validator, f_int 0,97-8,51 chez lui ; à lire comme ≈ 1,3-2,4), soit ~4,05 trajets/jour par navetteur : il **absorbe l'échange hors domicile-travail** (ni MOBPRO ni f_nav ne distinguent le motif) ; ce n'est pas un nombre de navetteurs.
- **L'ajustement est journalier** (somme sur 24 h des moyennes horaires de 93 stations) ; il ne contraint aucune heure. Le facteur est extrapolé aux portes sans station qui les voie directement (voir plus bas : c'est ce qui casse l'accord).
- Hypothèses sans source, avec sensibilité : (1) `TRIPS_PER_WORKER` : 1 aller + 1 retour (hérité de V1.6) ; non identifiable séparément de f_nav (le doubler divise f_nav par deux, demande inchangée) ; (2) rayon 3 000 m (repris de H11) ; (3) fenêtres ci-dessus ; (4) couche interne ∝ (résidents + emplois voiture MOBPRO)/2, non séparée en livraisons / taxis / autres ; (5) coupure du résidu à 0. eqasim (G6) remplacerait 1, 3, 4 (horaires et motifs) et la partie externe de f_nav.
- Taille de couche et f_nav restent mal séparés (corrélation des colonnes 0,72 ; r = 0,60 ; somme prédite 876 025 contre 1 083 260 observés, −19 %, moindres carrés non pondérés).

## c) Écart horaire demande − observé (jours de calage, affectation statique par heure de départ ; « hors vidange » sans objet sans simulation)
À 8 h et 18 h, 93 stations éloignées / 493 stations de calage : **V1.7 −8 % / −10 % (93), +52 % / +12 % (493)** ; V1.6 −37 % / −35 % (93), +4 % / +5 % (493). Jour : V1.7 −12 % (93), +24 % (493) ; V1.6 −39 %, +5 %.
Écart (%) par heure de départ, h = 0 à 23 :
| | 0-4 | 5-11 | 12-23 |
|---|---|---|---|
| V1.7, 493 | +5, +4, +5, +4, +5 | +51, +51, +51, +52, +51, +51, +51 | +12, +12, +12, +13, +12, +12, +12, +12, +13, +12, +12, +12 |
| V1.7, 93 | −9, −11, −10, −5, +4 | −15, −16, −11, −8, −10, −10, −10 | −12, −13, −12, −12, −10, −10, −10, −12, −16, −20, −20, −21 |
| V1.6, 493 | +7, +11, +13, +12, +8 | +4, +4, +4, +4, +4, +4, +4 | +3, +4, +4, +4, +4, +4, +5, +5, +4, +6, +7, +7 |
| V1.6, 93 | −44, −43, −41, −38, −36 | −42, −41, −38, −37, −39, −39, −38 | −38, −37, −37, −37, −36, −35, −35, −37, −40, −42, −43, −42 |

**Ce qui reste : sur les 489 stations, une marche subsiste (+5 % de 0 à 4 h, +51 % de 5 à 11 h, +12 % de 12 à 23 h), soit un rapport 1,51 / 1,12 = 1,35.** Elle vient pour environ 60 % de la construction (volume total 1,205 × D×profil de 5 à 11 h : ln 1,205 / ln 1,35) et pour environ 40 % de la répartition spatiale. L'affirmation de v2 « la marche n'est plus due aux masses » est retirée.
Diagnostic par source (`tools/m4_diag_sources.py`, charge statique tout-ou-rien à vide, 396 stations de calage à moins de 3 km d'une porte) : à 8 h, tout l'aller (329 067 : entrants 249 548, sortants 49 438, navettes internes 30 081) est comparé au **total observé** 192 978, soit +70 % ; les entrants seuls font +29 % du total observé. À 18 h, retour + couche = 232 545 contre 195 095 observés (+19 %). Ces chiffres ne prouvent pas une surestimation des entrants : l'affectation tout-ou-rien concentre les trajets près des portes et ce n'est pas écarté. Le f_nav ajusté à l'intérieur de Paris peut ne pas se transférer aux flux d'échange (hypothèse). Proposition non appliquée : un facteur propre aux échanges, calé sur les stations proches des portes ou sur des comptages par sens (non trouvés), et un volume hors domicile-travail aux portes.
**La courbe quasi plate sur les 93 stations est un résultat sur l'échantillon d'ajustement, pas une validation.**

## Sensibilités (même construction, sans écriture)
| Variante | f_nav (IC95) | stations | couche | ent./sort. 8 h | écart 8 h / 18 h, 493 | idem 93 |
|---|---|---|---|---|---|---|
| base (5-12, 12-24 ; 3 000 m ; v3) | 2,02 (1,34-2,44) | 93 | 509 k | 76 818 / 19 228 | +52 % / +12 % | −8 % / −10 % |
| fenêtres 6-11 / 15-21 | 2,02 (1,19-2,40) | 93 | 688 k | 99 031 / 24 778 | +96 % / +32 % | +19 % / −12 % |
| fenêtres 4-13 / 13-24 | 2,02 (1,34-2,44) | 93 | 408 k | 63 644 / 15 925 | +26 % / +13 % | −23 % / −13 % |
| rayon 2 000 m | 1,45 (0,47-1,99) | 222 | 632 k | 55 039 / 13 769 | +15 % / +3 % | −27 % / −16 % |
| rayon 4 000 m | 0,00 | 10 | 1,65 M | 0 / 0 | +8 % / +8 % | −20 % / −18 % |
| réseau `network_paris` (hors v3) | 1,93 (1,29-2,35) | 93 | 526 k | 73 201 / 18 324 | +45 % / +12 % | −12 % / −12 % |
Lecture : le rayon change fortement f_nav (0,00 à 4 000 m avec 10 stations : dégénéré, à ne pas lire) ; plus la fenêtre est étroite, plus l'écart à 8 h grandit. v3 contre réseau de base : effet de quelques points (écart global 8 h +52 % contre +45 %), pas de changement de conclusion.

## d) Transit et périphérique (inchangé, rien corrigé)
Transit : 0 trajet. 290 stations ont leur candidat sur une arête `peripherique`, toutes `ambiguous` ; 0 `matched`, 0 `usable`, 0 dans le calage : aucun débit lu. Proposition de v1 inchangée (lever les ambiguïtés, décision PM sur les plis, gravité porte-porte, vérification DRIEAT).

## À vérifier à la main par PM
Fenêtres 5-12 h / 12-24 h ; décision sur un facteur d'échange distinct (stations proches des portes) ; couche interne nulle de 5 à 11 h par construction ; périphérique ; remplacement eqasim (G6).
