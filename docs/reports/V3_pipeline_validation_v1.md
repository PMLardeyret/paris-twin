# V3 pipeline : relecture indépendante avant l'estimation A (validator, 1er janv. 2027)

Objet : P1 `voies_generales.py` (b8127e5), P2 `offre_v3.py` (feccf63), P3 `sorties_v3.py` (6aded62), lignes du DEC-log du 1er janv. (calibration-scientist, project-manager), contre le protocole signé `S10_protocole_go_v3_v3.md` et ADR-013. Base : main = ef0770d.
Aucune estimation sur données réelles, aucun comptage lu, aucune station ni aucun jour tenus lus, aucun run du moteur. Lus : les deux extraits OSM bruts (`paris_highways.osm`, Overpass, base 2026-10-09 ; `ile-de-france-latest.osm.pbf`, Geofabrik, base 2026-11-17), le réseau `network_paris_v12c_v3`, `sensor_edges_v4`, `secteur_magenta_simule_v1`, `feux_secteur_refA_v3`, la colonne `classe` de la demande `provisional_couches_v2`, le code d'E6 (`engine/core/src/border.rs`, `incidence`). La liste des stations de calage a été obtenue par le seul lecteur prévu (`feux_reference.stations_admises`, via `splits_guard`). Scripts de la relecture (hors dépôt) : `/tmp/claude-1000/s/207771993470/scratchpad/a0/` (`extract.py`, `rule.py`, `missing.py`, `coh.py`, `bw.py`, `bw2.py`, `ten.py`, `series.py`, `topo.py`, `desc.py`).

```
VERDICT : REFUSÉ pour le démarrage de l'estimation A (deux bloquants ciblés ; le code de P2 et P3 est conforme au texte signé)
Bloquants (à corriger avant d'aller plus loin) :
- A0-B1 : voies à contresens comptées comme voies générales. Sur 107 arêtes à sens unique, le `lanes` du
  réseau est le total du way (contresens bus ou vélo compris, `lanes:backward` >= 1) ; la règle a_bas ignore
  `:backward` sur un sens unique et garde ce total. Touchés : 1 arête du secteur simulé (11886, sortie,
  Rue du 8 Mai 1945 : lanes 2, lanes:forward 1, psv:lanes:backward designated, donc voies_gen 2 au lieu de 1)
  et 14 séries de calage (hors secteur), dont 10 homogènes à <= 30 km/h, candidates à la population de A3.
  A est calculé une seule fois (§ 3.2 pt 8) : le sort de ces arêtes doit être tranché et daté AVANT A.
- U-B2 : la lecture de ū du DEC-log (« chaque tronçon compté une fois ») n'est pas calculable depuis
  l'incidence pour les tronçons nés dans le secteur (une ligne par arête parcourue, aucune ligne par tronçon).
  Règle écrite au point 3 ci-dessous ; à inscrire avant le calcul de ū (§ 10.1 pt 3).
Réserves (à documenter dans le mémoire) :
- P1-R1 expliquée, non bloquante : 0 arête du secteur, 0 arête des 489 séries de calage (point 1).
- Sources OSM différentes : réseau construit sur le PBF du 17 nov., A0 lit l'extrait Overpass du 9 oct.
- 6e cas « repli_sans_successeur » : étiquette seulement ; topologie du secteur à la tête des sorties.
- 108 arêtes changées hors secteur dont la liste de voies n'a pas la longueur de `lanes` (BD TOPO).
- 114 arêtes du secteur sur 580 fusionnent plusieurs ways ; A0 n'en lit qu'un (un seul `osm_way_id`).
- `--ubar-source` facultatif dans P2 : ū passé sans preuve de provenance jusqu'au contrôle du gel.
- Fusions de B (π, ρ_g) à critère propre : groupes finaux de B possiblement différents de ceux de A.
Vérifié par moi (commandes relancées, chiffres recalculés) :
- 38 tests synthétiques verts (test_offre_v3 25, test_sorties_v3 10, test_voies_generales 3) ; ruff propre.
- Règle a_bas réimplémentée d'après le texte : 22 594 arêtes, identité complète avec `voies_gen` ;
  1 192 arêtes changées, 1 194 voies retirées, 58 dans le secteur (= S7) ; 13 329 ways, 12 207 dans l'extrait.
- 489 séries de calage, 28 dans le secteur (= § 1) ; ū sur la demande v2 entière : 0,96392 et 0,92673 (= § 6).
Questions qu'un jury poserait sur ce résultat :
- Pourquoi un couloir bus à contresens compte-t-il comme voie de la circulation générale dans votre réseau ?
- Votre ū pondère-t-il les véhicules comme les voit une boucle (par passage) ou comme les compte la demande ?
- Les 10 ways relus n'étaient tirés que parmi ceux qui changent : comment avez-vous cherché les oublis ?
```

## 1. A0 (condition du § 3.0) : les 10 ways, la règle, P1-R1

**Les 10 ways : CONFORME.** Étiquettes lues par moi dans les deux extraits bruts (identiques dans les deux pour ces 10 ways). Le tableau de `P1_voies_generales_v1.md` est exact, arête par arête.
- 537428565 (double sens, `lanes=4`, `lanes:forward=2`, `lanes:backward=2`, `psv:lanes:backward=yes|designated`, `bicycle:lanes:backward` idem, `busway:left=track`) : arête 17482 (fwd) 2 → 2, arête 17483 (bwd) 2 → 1. Correct : la voie réservée n'existe que dans le sens backward ; `track` n'est pas une voie de la chaussée.
- Ways à 2 voies dont une réservée (41804912, 132318108, 666871299, 1063223356, 1354164577) : 2 → 1. Correct : liste de 2 positions égale à `lanes`, une position `designated` (ou `lanes:psv=1`) ; plancher non atteint.
- 19924554 et 35587980 : `psv:lanes=designated|yes|yes|yes` (avec `hov:lanes` et `emergency:lanes` qui ne changent rien) : 4 → 3. Correct.
- Le code (`suffixes`, `voies_reservees`, `voies_corrigees`, `lire_tags`) est identique, ligne à ligne, à `tools/s7_capacite.py` (diff : une ligne vide). Les 9 arêtes « reservees_sans_effet » ont toutes `lanes` = 1 dans le réseau et finissent à 1 : conforme à « jamais sous 1 ».

**La règle sur toute la population : RÉSERVE BLOQUANTE (A0-B1).** Le tirage de P1 ne portait que sur des ways qui changent ; il ne peut pas montrer un oubli. Sur toutes les arêtes :
- Deux critères, même constat : 107 arêtes à sens unique ont `lanes:backward` >= 1 et un `lanes` de réseau égal au `lanes` total du way (ex. rue de Sèvres, avenue Mac-Mahon) ; 109 ont un contresens étiqueté (`oneway:bus|psv=no` ou liste `:backward`) et `lanes:forward` < `lanes` = `lanes` du réseau. Les effectifs du secteur et des séries ci-dessous sont ceux du second critère. La voie à contresens (bus, taxi, vélo) entre dans `voies_gen`. Le texte signé dit « dans le sens de l'arête » pour les voies réservées, mais ne dit rien du `lanes` de départ ; le code applique le texte, c'est la règle héritée de S7 qui a un trou.
- Secteur : arête 11886 (rôle `sortie`), 2 voies générales au lieu de 1 : C_e et le stockage de cette sortie doublés (§ 4, E1).
- Séries de calage : 14 (iu_ac 417, 427, 713, 714, 1586, 1906, 1972, 4348, 4369, 4490, 4877, 6026, 6285, 6479), aucune dans le secteur ; 10 sont homogènes à <= 30 km/h. Pour elles x_s = c_s ÷ voies est sous-estimé d'un facteur (n−1)÷n si elles entrent dans la population de A3.
- Pourquoi bloquant : φ_e et φ_g sont calculés une fois (§ 3.2 pt 8) ; une correction après A serait faite après lecture des chiffres. Le producteur choisit la forme ; la décision (corriger, ou garder en limite écrite) est datée avant A, et toute modification de `voies_generales_v1.parquet` repasse par moi (règle 15).

**P1-R1 (1 908 arêtes sans étiquette) : RÉSERVE non bloquante, cause établie.**
- Les 13 329 ways du réseau sont TOUS dans le PBF du 17 nov. (source du réseau, SOURCES.md) ; 1 122 manquent à l'extrait Overpass du 9 oct. (requête limitée à la surface administrative INSEE 75056).
- 1 045 de ces ways (1 759 arêtes) n'ont pas été modifiés après la base Overpass : ils sont hors de la limite administrative de Paris (noms relevés : quai Marcel Dassault, boulevard Richard Wallace, avenue de Gravelle, rue de Paris, avenue du Général de Gaulle…). 77 ways (149 arêtes) ont été modifiés après le 9 oct., dont 11 créés (version 1).
- Effet : dans le PBF, 3 de ces ways seulement portent une étiquette de voie réservée. A0 calculé sur le PBF change 1 198 arêtes (1 200 voies) au lieu de 1 192 (1 194) : 8 arêtes diffèrent entre les deux extraits, 4 faute de way et 4 par des étiquettes modifiées entre les deux dates. Secteur : 0 arête sans étiquette, 0 écart entre les deux extraits. Séries de calage : 0 arête sans étiquette sur leurs chaînes.
- À écrire : l'étiquette `etiquette_absente` signifie « hors de l'extrait Overpass (hors limite administrative ou modifié après le 9 oct.) », pas « sans voie réservée » ; A0 et le réseau ne lisent pas le même extrait.

**Autres réserves d'A0 (non bloquantes).**
- 108 arêtes changées hors secteur ont une liste `*:lanes` d'une autre longueur que le `lanes` du réseau (surtout `source_voies` = `osm_bdtopo`) : on retire une position OSM d'un nombre de voies BD TOPO. Secteur : 58 sur 58 cohérentes (longueur de liste = `lanes`).
- 114 arêtes du secteur sur 580 fusionnent plusieurs ways (`n_osm_ways` > 1) ; le réseau ne garde qu'un `osm_way_id`, A0 ne lit que lui. Non vérifiable ici ; les 58 arêtes changées du secteur coïncident avec S7.
- 8 arêtes à double sens portent une liste sans suffixe avec `designated`, ignorée par la règle ; 0 dans le secteur.

## 2. Choix littéraux de P2 et P3 (DEC-log du 1er janv.)

| Choix | Verdict | Motif |
|---|---|---|
| Plafond de classe min(C_e, C_e (1 − π (1 − ρ_g))) | CONFORME | Identique à la formule du § 4.2 tant que ρ_g <= 1 ; le § 9.4 (signé) exige « plafond <= C_e ». N'agit que si ρ_g > 1, cas publié (`rho_g_sup_1`). |
| 6e cas « repli_sans_successeur » | CONFORME, RÉSERVE | Même issue que les trois replis du texte (dernière arête, γ = 1) : étiquette publiée en plus, pas de changement de méthode. Réserve : la descente lit la topologie du secteur simulé ; à la tête des sorties, elle ne voit pas les successeurs hors secteur. Rejoué sur les 28 séries de calage du secteur avec les nœuds de `feux_secteur_refA_v3` : E*(s) identique sur les deux topologies pour 28 sur 28 ; seule l'étiquette de 550 change (sans successeur dans le secteur, convergence dans Paris). Sans aucun feu, 4980 descendrait dans le secteur jusqu'à 3619 alors que Paris donne une bifurcation : à recompter avec le vrai `--signals-audit` et à publier avec les deux étiquettes. |
| Fusions {G1, G2, G3} → {G1, G2+G3} → {G1+G2+G3} | CONFORME | Lecture littérale de « sinon G3 est fusionné avec G2 ; sinon les trois » ; effectifs comptés au moment du calcul ; médiane non atteinte = φ_g = 1. τ_g, π et ρ_g : même séquence, critère propre (« sinon mêmes fusions »). Réserve : les groupes finaux de B peuvent différer de ceux de A, à publier côte à côte. |
| q̃ à 20 h : repli direct sur toutes les heures | CONFORME | 20 h n'appartient à aucune tranche du § 4.1 ; l'échelon « tranche » est vide, l'échelon suivant s'applique. |
| Filtre `usable` seul pour la chaîne | CONFORME, vérifié sur les données | `sensor_edges_v4` : 1 785 lignes `usable`, toutes `observe` = vrai ; aucune ligne `usable` à `observe` faux ou nul. Filtre identique à `feux_reference.arcs_observes` (lecteur cité au § 1). |
| Chaîne en ordre `seq` ou inverse selon la contiguïté | CONFORME | Les 28 séries du secteur : chaîne entièrement dans le secteur, contiguë, même ordre sur la topologie du secteur et sur celle de Paris. |
| « heures 1 à 4 h » = 1, 2, 3, 4 | CONFORME | Même liste que S7 (`NUIT = [1, 2, 3, 4]`), sur laquelle le seuil de 5 % a été fixé. |
| Fichier des boucles : chaînes entièrement dans le secteur | CONFORME | Les 28 séries du secteur le sont toutes ; aucune n'est perdue. |

**Constantes du § 8 contre le code : aucun écart.** BIN_K 2, Q_ENV 0,95, MIN_BIN 5, MIN_H 200, MIN_BINS 4, DESC_PTS 5 (identiques à `offre_calage.py`) ; N_CONG_MIN 30, J_CONG_MIN 10 ; NUIT_H 1-4, K_NUIT 15, NF_NUIT_MAX 0,05 ; BOOT_JOURS 500, BOOT_SERIES 2 000, SEED 20270102 ; V_MAX_POP 30 ; KM_N_MIN 30, KM_EV_MIN 10 ; PHI_MAX 1 ; alerte φ_g 800÷1 800 ; DESCENTE_MAX 3 ; K_LIBRE 10, Q_LIBRE_MIN 50, TAU_N_MIN 10 ; alerte v_b 5-30 km/h ; alerte k_crit 10-25 % ; K_B 30, B_JOURS_MIN 20, B_N_MIN 5, tranches 6-9, 10-15, 16-19 ; alerte de réduction 10 % ; heures écrites 6 à 20. s₀ et l_eff lus dans `params.json`, non recopiés.

Formules relues contre le texte, sans écart : φ_e (saturante ; max avec φ_g(e) si censurée ou suspecte ; plafond 1, écart publié), départage du § 3.2 pt 7, γ̄_g (arêtes à plan du groupe final), φ_g, Kaplan-Meier (censures à valeur égale gardées dans n_i), τ_s et τ_g, occupation critique ĉ_g τ_g ÷ 3 600, C_e, p_{e,h} (>= 20 jours), q̃ et ses replis, plafond observé, conversion D coupé (φ÷ū et plafond en véh/h sans replafonnement).

Réserve : `--ubar-source` est facultatif (défaut vide) et P2 ne vérifie pas ū contre la proposition ni contre l'incidence ; seul le contrôle du gel (§ 6) rattrape une erreur, après A.

## 3. ū (§ 6) : lecture du DEC-log NON CONFORME ; règle écrite ici (U-B2)

Texte signé : « ū = uvp moyen des tronçons a priori du secteur, fenêtre 6-19 h, lu dans l'incidence de `--border-only` (colonne `classe`, moyenne des graines) ». La lecture du DEC-log (tous les tronçons, nés dans le secteur compris, chacun une fois, par heure d'entrée) a la bonne population mais un poids qui ne se lit pas dans l'incidence : E6 écrit une ligne par (source, classe, h_entree, arête, h_passage) et chaque tronçon compte 1 sur CHAQUE arête de son parcours (`border.rs`, `incidence`). Un tronçon de bordure peut être compté une fois (ligne où `edge_id` = `source`) ; un tronçon « interne » ne le peut pas (son arête d'origine n'est pas dans la table). La lecture retenue obligerait à lire la demande et les itinéraires, c'est-à-dire une autre source que celle du texte.

**Règle (à inscrire avant le calcul de ū, § 10.1 pt 3) :**
- ū = Σ_c uvp_c × N_c ÷ Σ_c N_c, avec N_c = Σ n sur les lignes de `incidence.parquet` du run `--border-only` a priori de classe c, **toutes sources** (edge_id d'entrée et « interne »), toutes arêtes, toutes heures de passage, **h_entree ∈ {6, …, 19} bornes incluses**, sommé sur les 10 graines du GO (rapport des sommes, égal au rapport des moyennes de graines ; pas la moyenne des rapports par graine).
- uvp_c : table du § 6 (car, taxi, van 1,0 ; hgv, bus 2,0 ; motorcycle 0,5), celles de la proposition commitée citée au § 10.1 pt 3. Une classe de l'incidence absente de la table (dont « sans_classe ») : arrêt, jamais un défaut à 1. La demande `provisional_couches_v2` (empreinte c52027fd…) a exactement les 6 classes de la table.
- Sens : chaque tronçon pèse le nombre d'arêtes du secteur qu'il parcourt, donc ū est la composition des passages sur les arêtes du secteur, la grandeur que voit une boucle quand elle compte des véhicules mélangés. C'est la seule moyenne « des tronçons » que l'incidence donne directement.
- Écrits dans `offre_v3_classes.json` : ū à 1e-12, N_c par classe, empreinte de l'incidence, commit de la proposition des uvp. Publié à côté, sans usage : la variante « un tronçon une fois » restreinte aux tronçons de bordure (lignes `edge_id` = `source`).
- La réserve S10v3-U se ferme quand cette règle est inscrite (DEC-log et `docs/RESERVES.md`) avant le calcul ; aucune relecture de plus n'est nécessaire si la règle est reprise mot pour mot.

## 4. Étanchéité : CONFORME

- P2 et P3 ne lisent les comptages que par `nuage`, après filtrage sur les stations de la population et les jours de calage, tous deux venus de `feux_reference.stations_admises` (via `splits_guard` : calage moins bordure, hors score et jumelles des tenues ; refus si une station tenue ou jumelle est admise ; refus sans fichier de splits). Aucune autre lecture du fichier de splits que `splits_hash` (provenance).
- Population par défaut : calage seul (`population=("calage",)`) ; la bordure n'entre qu'avec `--avec-bordure`, dans des fichiers suffixés ; P3 reprend la population inscrite dans `offre_v3_classes.json` principal. Tests verts : `test_bordure_ignoree_par_defaut_et_sensibilite`, `test_etancheite_du_split` (×3 hors admission = empreintes identiques, ×1,5 dans l'admission = empreintes changées), `test_deterministe_et_etancheite` (P3).
- Aucun fichier `offre_v3_*`, `sorties_v3*`, `surcharges_v3*`, `boucles_v3*` ni `incidence*` dans `data/processed` : aucune estimation n'a tourné avant cette relecture.

## L'estimation A peut-elle démarrer ?

**Non, pas encore.** Deux conditions, toutes deux avant A : (1) A0-B1 tranché et daté, et si `voies_generales_v1.parquet` change, nouvelle relecture de ce fichier seul ; (2) la règle de ū du point 3 inscrite. Le code de P2 et de P3 n'a pas à changer pour ces deux points, sauf la réserve `--ubar-source`. Les autres réserves ne bloquent pas A.
