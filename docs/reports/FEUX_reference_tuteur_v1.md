# Feux du secteur : référence synthétique — sources et recette (v1, 26 nov. 2026)

> Recherche du tuteur (Claude, claude.ai) pour la tâche 2.1 (ADR-007, décision 4, option A). Avis, pas une décision.
> Les constantes proposées (§ 5) passent par `docs/params_proposal.toml` ; PM seul recopie.
> **Vérif.** ● lu ce jour par extraction en ligne · ◐ lu en partie, ou source secondaire · ○ non vérifié · « calculé ici » = calcul du tuteur.
> Lu dans le dépôt au commit `0083972` : `engine/core/src/signals.rs`, `docs/reports/H9_capacite_v1.csv`, `docs/TIMING_RESEARCH.md`, `docs/reports/ADR003_fiche_secteur_v3.md`. Aucun code du dépôt n'a été exécuté.

## L'essentiel

1. **Paris coordonne ses feux.** Plus de 200 ondes vertes, réglées aujourd'hui à 30 km/h (20 km/h là où le vélo domine, 40 km/h à l'origine), chacune dans un seul sens (S1, S2).
2. **Cycles de jour : 80 à 90 s.** La Ville déclare 80 s, exceptionnellement 90 s. Un plan réel publié (Grands Boulevards, 2013) donne 90 s en journée, 70 s de 12 h à 14 h, 60 s la nuit (S3).
3. **Le moteur en est loin.** Cycles de 50 à 57 s sur Magenta, Strasbourg, le Fbg Saint-Martin et Voltaire dans l'audit H9 du 21 nov., et décalages nuls partout (`signals.rs`). Deux écarts : des cycles courts, donc 7 à 9 points de capacité perdus en temps morts (calculé ici), et aucune onde verte.
4. **Les boucles n'identifient que le produit « débit de saturation × part de vert ».** Avec 1 800 véh/h (valeur de Paris, S3), la part de vert d'une approche saturée s'estime par débit maximal / (voies × 1 800). Sur les chiffres publiés des Grands Boulevards, l'écart au vrai plan ne dépasse pas 0,02 en journée (calculé ici ; un seul site, donc une illustration).
5. **Trois inconnues restent** : le sens et la vitesse de l'onde sur chaque axe, et le cycle en vigueur en 2025. D'où trois références (A, B, C) et une demande minimale à la Ville (§ 6).

## 1. Ce que disent les sources

| Sujet | Ce qu'on y lit | Source | Vérif. |
|---|---|---|---|
| Ondes vertes à Paris | Plus de 200. Conçues pour maximiser le débit automobile, à 40 km/h. Utilisées aujourd'hui pour modérer la vitesse : 30 km/h, voire 20 km/h où le vélo est très majoritaire | S1, p. 25 | ● |
| Ondes vélo | 20 km/h retenus : la moitié des cyclistes roulent entre 18 et 22 km/h. Une onde n'existe que dans un sens. L'interdistance des carrefours fixe la durée du cycle. Ne pas pénaliser les bus. Aucune liste d'axes | S2, § II.4 | ● |
| Principe | Sur un axe, un véhicule à vitesse constante voit les feux passer au vert à mesure qu'il avance | S4 | ● |
| Cycle déclaré par la Ville | 80 s, exceptionnellement 90 s | S3, annexe 2, p. 57 | ● |
| Cycle, autres repères | 50 s la nuit, 90 s le jour sur les axes chargés, 120 s avec tramway ; plans par période | S4 | ● (18 nov.) |
| Plan réel, Grands Boulevards, sens est→ouest, 2 files (juin 2013) | 7 h-12 h : vert 37 s, cycle 90 s · 12 h-14 h : 26 s, 70 s · 14 h-21 h : 32 s, 90 s · 21 h-7 h : 23 s, 60 s. Part de vert : 0,36 à 0,41 | S3, annexe 3, p. 59-60 | ● |
| Plan réel, Grands Boulevards, sens ouest→est, 1 file | Vert 55 s, cycle 90 s, identique toute la journée. Part de vert : 0,61 | S3, p. 59 | ● |
| Débit de saturation | 1 800 véh/h, valeur habituelle à Paris (2 200 sur les voies rapides). Maxima par file ramenés au vert : 1 383 à 1 906 véh/h. Le rapport juge 1 800 atteint, et plutôt haut | S3, p. 31, 35, 57, 60 | ● |
| Boucles | À 80 m en amont des feux | S3, p. 59 | ● |
| Règlement | Jaune 3 s ; vert minimal 6 s ; dégagement à 10 m/s (véhicules) et 1 m/s (piétons) ; attente maximale 120 s | S5 | ● (18 nov.) |
| Pratique d'une autre métropole (Lyon, 2023) | Onde à 8 m/s (30 km/h), obligatoire. Même cycle pour tous les carrefours d'une coordination. 75 s recommandés en pointe, moins la nuit. Pas de coordination la nuit. Dégagement des véhicules à 7 m/s | S6, fiches 2.1, 2.2, 3.3 | ● (deux tiers du guide) |
| Doctrine nationale | Onde au moins dans un sens, dans les deux selon l'interdistance ; « onde modérante » | S7 | ◐ |
| Carrefour à deux phases | Cycle nominal de 60 à 70 s | S8 | ◐ |
| Bd de Magenta | Emprise de 30 m ; traversée piétonne ramenée de 20 m à 12,8 m ; jusqu'à 1 400 véh/h par sens avant le réaménagement | S9 | ◐ |
| Magenta et le vélo | Compteur souvent au-dessus de 13 000 cyclistes par jour | S10 | ◐ |
| Vitesse limite | Magenta, Strasbourg et le Fbg Saint-Martin ne figurent pas dans la liste des voies restées à 50 km/h | S11 | ◐ |
| Comparaison | Jumeau de Barcelone (SUMO) : vrais plans indisponibles, feux adaptatifs par défaut partout | S12, § 2.2 | ● |
| Outils existants | `tlsCycleAdaptation.py` (cycle et verts de Webster), `tlsCoordinator.py` (décalages d'après la demande) | S13 | ◐ |

## 2. État du moteur, lu dans le dépôt

- Un plan = cycle, décalage (`offset_s`), phases. La phase 0 démarre à t ≡ décalage (modulo le cycle). **Le décalage existe donc déjà ; `reconstruct` le met à zéro partout.**
- Un seul plan par carrefour : pas de plages horaires.
- Deux phases par carrefour. Verts de Webster sur des taux par classe de voie, sans source (`data/params.toml`).
- Audit H9 (21 nov., réseau V1.2, paramètres de test) : cycle de 50 s sur la plupart des arêtes à feu de Magenta, du Fbg Saint-Martin et de Voltaire, 56,7 s sur Strasbourg. À recalculer avec les paramètres actuels.
- Temps morts (calculé ici) : 2 phases × 4 à 5 s. À 50 s de cycle, ils prennent 16 à 20 % du temps ; à 90 s, 9 à 11 %. D'où les 7 à 9 points de capacité.
- Débits observés, 99e centile horaire (même audit, par station) : 550 à 950 véh/h sur Magenta, 950 sur Strasbourg, 730 à 850 sur le Fbg Saint-Martin, 500 à 580 sur Voltaire.
- Repère (calculé ici) : Magenta compte 16 carrefours à feux sur 1,95 km, soit un feu tous les 130 m environ. À 30 km/h et 90 s, une onde à double sens demande des carrefours espacés d'un multiple de 375 m (vitesse × cycle / 2). Une onde dans un seul sens est donc l'hypothèse cohérente, comme le dit S2.

## 3. Recette de la référence

### Référence A « Paris documenté » (principale)

**Cycle.** Commun à tous les carrefours du secteur : 90 s de 7 h à 21 h. Ce plan de jour couvre les heures de pointe du GO / NO-GO. Les plages 12 h-14 h (70 s) et 21 h-7 h (60 s) s'ajoutent avant la Porte 3, dont les critères portent sur 24 h.

**Verts** (deux phases, intervert = jaune + rouge intégral).
1. Somme des verts affichés = cycle − 2 interverts.
2. Partage proportionnel aux taux critiques y = q / (voies × 1 800). q = débit de pointe observé si l'approche porte une station de calage ; sinon débit de la demande a priori (tâche 2.3) ; à défaut, taux par classe actuels, étiquetés.
3. Planchers :
   - vert ≥ 6 s (S5) ;
   - vert ≥ L + 1 s, où L est la longueur en mètres de la traversée piétonne franchie pendant cette phase. Dérivation du tuteur à partir de S5 (vert piéton de 6 s, dégagement à 1 m/s, intervert de 5 s), à faire valider. L vient de la largeur de chaussée de la BD TOPO, déjà dans `data/raw` ;
   - vert / cycle ≥ débit saturé / (voies × 1 800) sur les approches instrumentées qui saturent (occupation élevée, débit en plateau).
4. Si les planchers ne tiennent pas dans le cycle, le carrefour est signalé (troisième phase probable). Pas de correction silencieuse.

**Décalages.**
1. Axes = chaînes d'arêtes de même nom, classes `primary` et `secondary`, avec au moins trois carrefours à feux dans le secteur. Ordre : débit observé décroissant.
2. Sens servi = le plus chargé de la plage, d'après les stations de calage de l'axe.
3. Début de vert de la phase qui sert l'axe, au carrefour k : celui de l'ancre + distance(ancre → k) / v, modulo le cycle, avec v = 30 km/h.
4. Un carrefour déjà calé par un axe plus chargé sert d'ancre et ne bouge plus.
5. Décalage du moteur = ce début de vert − l'instant où cette phase démarre dans le cycle.
6. Carrefours hors axe : décalage nul.

C'est le principe de `tlsCoordinator.py` (S13), ce qui garde le plan B SUMO comparable.

### Variante B « Paris apaisé »
Cycle de jour de 80 s (S3, annexe 2). Onde à 20 km/h sur Magenta et Strasbourg, 30 km/h ailleurs (S1). Le reste comme A.

### Référence C « sans coordination »
L'état actuel : Webster par carrefour, décalages nuls. Borne basse.

Étiquette : `reference_synthetique_A`, `_B`, `_C` dans les plans, les sorties et les figures (ROADMAP 1f). Si la Ville répond, ses plans deviennent la référence D.

## 4. Trois échantillons de test

| # | Test | Ce qu'il prouve | Attendu |
|---|---|---|---|
| T1 | **Vérité « onde verte »** (nouveau test du moteur). Couloir à sens unique de 6 feux espacés de 125 m, 30 km/h, cycle 90 s, vert 45 s, demande sous la capacité | Le signe et la convention des décalages | Avec les décalages de la recette : retard nul aux feux 2 à 6, à un pas de temps près. À décalages nuls : retard positif, égal au calcul à la main. Signe inversé : échec |
| T2 | **Grands Boulevards**, seul plan réel publié. (a) Retrouver les deux sites en recoupant les débits horaires de juin 2013 avec les maxima du rapport. Sens est→ouest, 2 files : environ 1 570 véh/h de 7 h à 12 h, 1 250 de 12 h à 14 h, 1 310 de 14 h à 21 h, 1 060 la nuit (calculé ici : maximum par file × part de vert × 2). (b) Appliquer la recette des verts à ces sites avec les comptages de 2025 | L'erreur de la recette sur un cas réel | Écart sur la part de vert rapporté tel quel. Deux sites : une illustration, pas une validation |
| T3 | **Secteur sous A, B et C** (tâche 2.8), mêmes métriques pour les trois | Ce que le verdict du 22 déc. doit aux feux | Si le GO / NO-GO change d'une référence à l'autre, c'est une réserve bloquante |

Le fichier de 2013 appartient au jeu de comptages déjà utilisé (Ville de Paris, ODbL) ; il s'archive avec le skill `data-archive`. Si un site retrouvé tombe dans le secteur, son plan se charge comme « plan publié 2013 ».

## 5. Constantes proposées (pour `docs/params_proposal.toml`)

```toml
[signals.reference]                    # tâche 2.1, ADR-007 décision 4, option A
cycle_jour_s = 90.0                    # A. SOURCE : Cerema 2014, annexe 3, p. 59-60 ; paris.fr, PC Circulation. Variante B : 80.0 (Cerema 2014, annexe 2, p. 57)
cycle_midi_s = 70.0                    # 12 h-14 h. SOURCE : Cerema 2014, annexe 3
cycle_nuit_s = 60.0                    # 21 h-7 h. SOURCE : idem (paris.fr dit 50 s)
plages_h = [7, 12, 14, 21]             # SOURCE : idem
vitesse_onde_kmh = 30.0                # A. SOURCE : Ville de Paris 2021, réponses à la consultation 30 km/h, p. 25. Variante B : 20.0 sur Magenta et Strasbourg
vert_min_s = 6.0                       # SOURCE : IISR 6e partie, art. 110 (le fichier verrouillé porte 7.0)
vitesse_degagement_pieton_mps = 1.0    # SOURCE : IISR 6e partie, art. 110
```

`supply.saturation_flow_vphgpl = 1800` : S3 (p. 31, 35 et 57) en donne une source parisienne. L'étiquette « SOURCE A VERIFIER » peut être levée après lecture du PDF par PM.

## 6. Ce qui reste inconnu

1. Le sens et la vitesse de l'onde sur Magenta, Strasbourg, le Fbg Saint-Martin et les Grands Boulevards.
2. Le cycle en vigueur en 2025, par plage horaire. Les plans publiés datent de 2013.
3. Les carrefours à plus de deux phases (République, Strasbourg-Saint-Denis, gare de l'Est).
4. La micro-régulation : priorité bus, appels piétons.

**Demande minimale à la Ville** : les points 1 et 2 tiennent sur une page. Les ajouter à la relance augmente les chances d'une réponse, même sans export complet.

Sans réponse, ces inconnues se lisent aussi sur place en une demi-heure, ou sur une vidéo publique de l'axe. Non testé.

**Paris entier (tâche de fond)** : la même recette s'applique hors secteur (cycle commun de jour, ondes sur les axes). Candidate pour une fiche d'expérience, après EXP-1.

## 7. Non vérifié

- **Couleur du texte des PDF** : lecture par extraction en ligne ; l'espace de travail ne peut pas télécharger les fichiers. Aucune consigne adressée à une IA n'apparaît dans les extraits lus.
- S3 : les noms des sites des Grands Boulevards ne sont pas dans le rapport. Le débit de 1 427 véh/h du sens ouest→est est sans doute déjà ramené au vert (sinon il vaudrait 2 335 véh/h par file) : à relire.
- S6 : dernier tiers du guide non lu. S9, S10 et S11 sont des sources secondaires.
- Le plancher piéton (vert ≥ L + 1 s) est une dérivation du tuteur.
- Les cycles de 50 à 57 s viennent de l'audit du 21 nov. (réseau V1.2, paramètres de test).
- Rien ne dit que les plans de 2013 sont encore en vigueur.
- Références de méthode à citer seulement après lecture : Webster (1958) ; Little, Kelson et Gartner (1981), MAXBAND ; Robertson (1969), TRANSYT.

## Sources

- **S1** Ville de Paris. *Généralisation de la limitation de vitesse à 30 km/h sur Paris : réponses de la Ville aux avis et observations* (fichier du 10 mars 2021). https://cdn.paris.fr/paris/2021/03/10/54c63f5e89ac37514d5bbd51dfc6f1c3.pdf
- **S2** Conseil de Paris. *2021 SG 84 « Paris 100 % cyclable », communication relative au Plan vélo 2021-2026*, § II.4. https://a06-v7.apps.paris.fr/a06/jsp/site/plugins/odjcp/DoDownload.jsp?id_entite=55422&id_type_entite=6
- **S3** Cerema, Direction territoriale Méditerranée (V. Battaglia, Y. Lagarde). *Impact du cycle de feux sur la capacité, l'acceptabilité de l'attente aux feux et la sécurité, rapport d'étape phase 1*, déc. 2014. https://cerema.fr/fr/system/files/documents/2017/10/141215-impact_cycles_de_feux_sur_capacite_acceptabilite_securite_cle5ce45e.pdf
- **S4** Ville de Paris. *Dans les coulisses du PC Circulation*. https://www.paris.fr/pages/dans-les-coulisses-du-pc-circulation-7564
- **S5** *Instruction interministérielle sur la signalisation routière*, 6e partie, art. 110. https://equipementsdelaroute.cerema.fr/IMG/pdf/iisr_6epartie_vc_20250904.pdf
- **S6** Métropole de Lyon. *Guide de conception des carrefours à feux*, v1, juil. 2023. https://labdesespacespublics.grandlyon.com/app/uploads/2024/01/Guide-de-conception-des-carrefours-a-feux_v1b_compressed-1.pdf
- **S7** Certu. *Carrefours urbains, guide*, mise à jour 2010 (copie). https://www.mayotte-bum.fr/app/uploads/2023/06/Guide-des-carrefours-urbains.pdf
- **S8** Cerema, présentation de la fiche « règle des 120 secondes ». https://www.strmtg.developpement-durable.gouv.fr/IMG/pdf/4.4_cerema_fiche-120s.pdf
- **S9** Global Designing Cities Initiative. *Global Street Design Guide*, étude de cas « Boulevard de Magenta ». https://globaldesigningcities.org/publication/global-street-design-guide/streets/avenues-and-boulevards/large-streets-transit/case-study-boulevard-de-magenta-paris-france/
- **S10** Ville de Paris. *Plan vélo 2021-2026, dossier de presse* (extrait de recherche seulement). https://cdn.paris.fr/paris/2025/04/23/plan-velo_dossier-de-presse_fr-2024-web-W8kI.pdf
- **S11** L'argus (2021). *Paris. Les rues qui restent limitées à 50 km/h*. https://www.largus.fr/actualite-automobile/paris-les-rues-qui-restent-limitees-a-50-kmh-10707399.html
- **S12** Argota Sánchez-Vaquerizo, J. (2022). *Getting Real: The Challenge of Building and Validating a Large-Scale Digital Twin of Barcelona's Traffic with Empirical Data*. ISPRS Int. J. Geo-Inf. 11(1), 24. https://mdpi.com/2220-9964/11/1/24
- **S13** SUMO. *Tools/tls*. https://sumo.dlr.de/docs/Tools/tls.html

## Ligne pour docs/AI_LOG.md

`[Claude (claude.ai), 2026-11-26] was used for a source search on Paris signal timing and coordination, and for drafting the specification of a synthetic reference signal plan (task 2.1).`
