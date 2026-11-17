> **Note v4 (17 nov. 2026)** : document de référence méthodologique (numérotation des étapes citée par les agents). Les dates de ce document sont caduques et, en cas de contradiction (traitement d'`etat_barre`, version d'eqasim, nombre de plans rejoués, journées complètes), **les ADR et `CLAUDE.md` priment** : le calendrier fait foi dans `docs/PROGRAMME.md`, le périmètre dans `docs/decisions/ADR-001_perimetres.md` (Paris entier simulé, secteur calé), la V1 dans `docs/BRIEF.md`.

# Feuille de route — mémoire « jumeau numérique de Paris »

Légende de la colonne « Qui » :
- **PM** : toi seul (décision, demande administrative, rédaction, oral).
- **CC** : Claude Code peut le faire de bout en bout, tu valides.
- **PM+CC** : Claude Code produit, mais tu dois trancher ou vérifier à la main.

Chaque étape a un **critère de sortie** : on ne passe pas à la suivante sans lui. Les prompts sont numérotés `[Px]` pour la convention du projet.

---

## Semaine 0 · 5-9 octobre — Dépôt et cadrage

| # | Tâche | Qui | Livrable |
|---|---|---|---|
| 0.1 | Déposer le sujet sur apps.edhec.edu/thesis (anglais, titre enveloppe) | PM | Titre : *Can a Digital Twin Validated on Observed Traffic Guide a Policy That Changes Driver Behaviour? Traffic Signal Optimisation in Paris Under Driver Adaptation* |
| 0.2 | Indiquer un directeur préféré : prof data/opérations/transport (PDF corps professoral) | PM | — |
| 0.3 | Écrire à la Direction de la Voirie et des Déplacements : plans de feux (cycle, partage du vert, décalages) d'un quartier, proposition de partage des résultats | PM | mail envoyé, trace dans `docs/CONTACTS.md` |
| 0.4 | Vérifier si les candidatures au projet de conseil DAAI × SOC sont ouvertes (Blackboard) | PM | décision |
| 0.5 | Initialiser le dépôt : `CLAUDE.md`, `.claude/agents/`, `data/SOURCES.md`, `docs/AI_LOG.md`, CI `cargo test` | CC `[P1]` | dépôt propre |

**Critère de sortie** : sujet déposé, mail parti, dépôt initialisé.

---

## Étape 0 · 10-24 octobre — Vérité terrain et choix du quartier

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 0a | Télécharger comptages permanents 2025 + historique 2023-2024 + référentiel Lambert 93 ; comptages multimodaux ; compositions du trafic ; signalisation lumineuse (inventaire) ; MOBPRO RP2023 | CC `[P2]` | data-engineer |
| 0b | Nettoyer : décaler `t_1h` d'une heure (horodatage fin de période), traiter les changements d'heure, exclure `etat_barre` 2/3 et journées incomplètes 5-23 h, vérifier conservation du débit entre grands carrefours | CC `[P3]` | data-engineer |
| 0c | Apparier chaque arc capteur aux arêtes OSM (tampon, Hausdorff, cap, nœuds amont/aval) ; rapport d'ambiguïtés | CC `[P4]` | data-engineer |
| 0d | Cartographier la densité de capteurs **avec débit** (pas seulement occupation) par arrondissement et par quartier candidat | CC `[P5]` | data-engineer |
| 0e | **Choisir le quartier** : ≥ 30 stations avec débit, ≥ 20 carrefours à feux, portes bien délimitées, un axe majeur. Candidats probables : secteur Bastille-Nation (11e/12e) ou Montparnasse (14e/15e) | PM+CC | toi tranches |
| 0f | Constituer les journées types : mardi-jeudi hors vacances 2025 ; tirer au sort 3 lots disjoints (calage 60 % / validation 20 % / réserve 20 %) ; 10 plis de stations | CC `[P6]` | calibration-scientist |
| 0g | Calculer le profil 24 h du quartier (débit, occupation, état) et la variabilité jour à jour par station (σ) | CC `[P7]` | calibration-scientist |

**Critère de sortie** : quartier choisi, arcs appariés sans ambiguïté, lots de jours figés dans `data/splits.json`, profil 24 h en figure.

**Ce que tu dois vérifier toi-même** : ouvre 10 appariements au hasard sur une carte. Si plus d'un est faux, on refait 0c.

---

## Étape 1 · 20 octobre - 10 novembre — Moteur minimal et calage de l'offre

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 1a | Moteur Rust V1 : graphe du quartier, véhicules individuels, feux à temps fixe, pas de piétons, pas de rendu. Graine, conservation des véhicules, export débit/occupation/vitesse par arête et par heure | CC `[P8]` | sim-engineer |
| 1b | Tests de vérité : (i) conservation ; (ii) carrefour isolé à demande constante → l'optimiseur retrouve le cycle de Webster ; (iii) nuage débit-occupation reproduit la forme d'un diagramme fondamental, occupation critique 12-15 % | CC `[P9]` | sim-engineer puis validator |
| 1c | Mesurer le temps d'une simulation (1 h simulée, quartier, demande synthétique). Décider : optimisation par tranche horaire ? serveur loué ? | PM+CC `[P10]` | sim-engineer |
| 1d | Calage de l'offre : vitesses libres par limitation, débit de saturation réglé sur les maxima des nuages débit-occupation observés (cible FHWA ≈ 1 800 véh/h de vert/voie), multiplicateurs de capacité par classe de voie (couloirs bus, pistes absentes d'OSM), 10 réplications par valeur | CC `[P11]` | calibration-scientist |
| 1e | Regrouper les 5 150 nœuds « feux » OSM en carrefours ; dans le quartier, vérifier à la main contre l'inventaire de la Ville | PM+CC `[P12]` | data-engineer |
| 1f | Si plans de feux reçus : les charger. Sinon : plan de référence synthétique Webster + ondes vertes sur l'axe majeur, étiqueté « référence synthétique » partout | CC `[P13]` | sim-engineer |

**Critère de sortie** : les trois tests de 1b passent ; nuages simulés superposables aux observés ; temps de simulation connu.

**Décision PM à 1c** : si > 4 minutes-cœur par heure simulée, louer un serveur 16+ cœurs (~30-60 €/mois) **ou** réduire le quartier.

---

## Étape 2 · 1-20 novembre — Demande a priori

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 2a | Installer eqasim-france v1.5 ; test à taux 0,001 ; puis run complet (mémoire et durée à consigner) | CC `[P14]` | data-engineer |
| 2b | Extraire les trajets conducteur-voiture avec une extrémité dans le quartier (ou le traversant), par heure de départ ; convertir en véhicules (occupation 1,21) | CC `[P15]` | data-engineer |
| 2c | Recaler sur les parts voiture 2023 par liaison (interne 4 %, petite couronne 12 %, grande couronne 17 %) et contrôler les navetteurs avec MOBPRO | CC `[P16]` | calibration-scientist |
| 2d | Demander les microdonnées EGT H2020 via le directeur de mémoire (organisme public) — optionnel | PM | — |

**Critère de sortie** : totaux par liaison à ±10 % des marges EGT ; profil horaire de départ exporté.

---

## Étape 3 · 10-25 novembre — Couches manquantes et transit

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 3a | Ajouter utilitaires (16-17 %, 7-17 h), poids lourds (2-3 %, nuit pour > 29 m²), deux-roues motorisés (~17 %), taxis (~6 %, un quart la nuit), bus depuis le GTFS IDFM | CC `[P17]` | data-engineer |
| 3b | Transit : trajets eqasim banlieue-banlieue dont l'itinéraire affecté traverse le quartier + trafic externe enquête cordon DRIEAT ; injection aux portes, profil horaire des boucles de bordure | CC `[P18]` | data-engineer + calibration-scientist |
| 3c | Vérifier le mix simulé contre les sites de composition du trafic du quartier | CC `[P19]` | validator |

**Critère de sortie** : mix de véhicules à ±5 pts des compositions ; débits aux portes à ±15 %.

---

## 30 novembre — GO / NO-GO (décision PM)

Lancer le calage préliminaire (étapes 5-6 en version rapide) et lire les métriques :
- **GO** si somme horaire < 10 % et ≥ 55 % GEH < 5 en pointe avant affinage → continuer sur le moteur Rust.
- **NO-GO** sinon → **les expériences passent sur SUMO** (netconvert OSM, routeSampler, tlsCycleAdaptation, GA via TraCI). Le moteur Rust devient un chapitre de comparaison. Le mémoire ne change pas de question.

---

## Étape 4-5-6 · 1-20 décembre — Itinéraires, comptages, affinage

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 4a | Routage itératif : part de conducteurs guidés p_guided ∈ {0,3 ; 0,5 ; 0,7}, fraction qui réassigne par itération 10 %, arrêt à stabilité des flux | CC `[P20]` | sim-engineer |
| 5a | Correction par les comptages : programme linéaire type routeSampler (scipy) sur routes candidates tirées de l'a priori, bornes ±30 % autour de l'a priori ; publier l'écart à l'a priori | CC `[P21]` | calibration-scientist |
| 6a | SPSA sur ≤ 12 paramètres (capacités par classe, facteurs horaires, dispersion du choix d'itinéraire) ; objectif = erreur quadratique normalisée des débits + désaccord sur l'état ; ~200 itérations × 2 × 3 réplications | CC `[P22]` | calibration-scientist |
| 6b | Rapport de calage : tableau des critères du CLAUDE.md, par tranche horaire, stations de calage vs retenues | CC `[P23]` | validator |

**Critère de sortie** : cibles du CLAUDE.md atteintes ou écarts documentés avec cause.

---

## Étape 7-8 · 20 décembre - 10 janvier — Validation et expériences naturelles

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 7a | Validation hors échantillon : jours retenus, plis de stations ; enveloppes FHWA (95 % dans ±1,96 σ, 2/3 dans ±1 σ) ; matrice de confusion des 4 états | CC `[P24]` | validator |
| 8a | JO 2024 : charger juillet-août 2024, mesurer la baisse observée dans le quartier, caler le paramètre d'évaporation pour la reproduire | CC `[P25]` | calibration-scientist |
| 8b | Périphérique 50 km/h (si le quartier le touche) ou ZTL en différence de différences : test de report | CC `[P26]` | calibration-scientist |
| 8c | **Outline (11 janvier)** : 5-10 p., ≥ 20 références vérifiées, méthode, échantillon, premiers résultats de calage | PM rédige ; literature-researcher vérifie les références ; thesis-editor relit | — |

**Critère de sortie** : outline rendue ; évaporation bornée [valeur JO ± littérature].

---

## Étape 9 · 11 janvier - 28 février — Optimisation et robustesse (le cœur)

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 9a | GA : individus = plans de feux des carrefours du quartier (cycle, partage du vert, décalage), contraintes IISR, population 50, 100 générations, fitness = temps total perdu, 3 journées types, 3 réplications | CC `[P27]` | optimizer |
| 9b | **Un optimum en cache-t-il un autre ?** 10 relances à graines différentes ; comparer les plans obtenus (distance entre plans, écart de fitness) ; comparer à Webster+ondes vertes et à un recuit simulé | CC `[P28]` | optimizer |
| 9c | **Laisser réagir** : réévaluer les 20 meilleurs plans avec routage adaptatif (p_guided varié) et évaporation bornée. Que reste-t-il du gain ? L'ordre des plans change-t-il ? | CC `[P29]` | optimizer + calibration-scientist |
| 9d | Robustesse : demande ±10-20 %, capacité ±10 %, ≥ 10 graines, jours retenus ; intervalles de confiance | CC `[P30]` | validator |
| 9e | Valorisation en euros : temps perdu × valeur du temps (fiches-outils DGITM), CO₂ via COPERT × valeur tutélaire | CC `[P31]` | calibration-scientist |
| 9f | Entretiens (3-5) : PC Lutèce, Cerema, bureau d'études → applicabilité des plans optimisés | PM | guide + comptes rendus |

**Critère de sortie** : tableau « gain brut → gain après adaptation → gain robuste », avec IC ; réponse à la question de recherche.

---

## Étape 10 · 1-31 mars — Rédaction

| # | Tâche | Qui | Agent |
|---|---|---|---|
| 10a | Plan détaillé et argumentation | PM | thesis-editor (structure seulement) |
| 10b | Figures et tableaux reproductibles depuis `results/` (script unique `make figures`) | CC `[P32]` | calibration-scientist |
| 10c | Vérification de chaque référence (DOI, pages, citation exacte) | CC `[P33]` | literature-researcher |
| 10d | Relecture anglais académique, format EDHEC (≥ 30 p. hors annexes, abstract, revue de littérature), déclaration IA depuis `docs/AI_LOG.md` | CC `[P34]` | thesis-editor |
| 10e | Dépôt Compilatio, inscription à la soutenance | PM | — |

---

## Étape 11 · avril - juin — Oral (50 % de la note)

| # | Tâche | Qui |
|---|---|---|
| 11a | 20 min de présentation + 20-40 min de questions ; chaque hypothèse du modèle justifiable | PM |
| 11b | Simulation d'oral : le `validator` joue le jury hostile (liste de 30 questions sur chaque choix de méthode et chaque ligne de code clé) | CC `[P35]` |

---

## Risques et parades (rappel)

| Risque | Parade |
|---|---|
| Moteur faux sans planter | Tests 1b obligatoires avant tout résultat |
| Calage « bon débit, mauvais état » | Occupation + vitesse dans la fonction objectif |
| Surapprentissage | Jours et stations retenus, jamais touchés avant 7a |
| Temps de calcul | Mesure à 1c ; tranches horaires ; serveur |
| Plans de feux non obtenus | Référence synthétique étiquetée ; gains relatifs seulement |
| Jury « c'est de l'ingénierie » | Euros, entretiens, recommandation à un décideur |
| Oral | Tu écris l'argumentation ; les agents ne rédigent pas |
