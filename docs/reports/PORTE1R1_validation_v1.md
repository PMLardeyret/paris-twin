# PORTE1-R1 : validation des tests de vérité à tL = 5 s (v1)

*Recopié par le project-manager depuis le compte rendu du validator (écriture bloquée par guard-bash, faux positif).*

validator, 28 déc. 2026. ADR-010, point 7. Pièces relues : `git diff` (non commité) de `engine/core/tests/truth.rs`, `engine/core/tests/data/params_v1.json`, `docs/PERF.md`, `docs/decisions/DEC-log.md` ; fichiers non suivis `engine/core/tests/fixture_sync.rs`, `docs/reports/PORTE1R1_calcul_t5_v1.md` ; `data/params.toml` (lecture seule) ; `engine/core/src/signals.rs`.

VERDICT : SIGNÉ AVEC RÉSERVES

## Réponse à la condition de PM (ADR-010, point 7), écrite noir sur blanc

**La nouvelle charge de t5 est justifiée par le calcul. Elle n'a pas été ajustée pour que le test passe.**

Il n'y a pas de nouvelle tolérance : les bornes de V/C ([0,7 ; 0,9) en nominal, [1,0 ; 1,09] en surcharge) et toutes les assertions sont identiques octet à octet dans le diff. Seule la charge de surcharge change, et elle change d'un facteur fixé par la formule, sans paramètre libre :

- Code moteur (`webster_greens`, `Plan::from_greens`) : la grille a 2 phases, y = 0,30 et C = 50 s aux deux valeurs de tL. À 4 s, C0 = 42,5 s est ramené à 50 s. À 5 s, C0 = 50 s.
- Vert effectif = vert affiché + Y + AR − tL. Le vert affiché vaut 20 s dans les deux cas, donc le vert effectif vaut 21 s à 4 s et 20 s à 5 s. La capacité est multipliée par 20/21 ; je l'ai recalculé moi-même à partir du code.
- `vc_a_priori` divise par s × g_eff / C. À trajets égaux, le V/C est donc multiplié par exactement 21/20. Je l'ai mesuré sur 150 paires (3 règles, 5 charges, 10 graines) : rapport de 1,0491 à 1,0511, ce qui fait 1,05 à l'arrondi à 3 décimales près. L'arête critique et les itinéraires ne changent pas.
- 12 500 × 20/21 = 11 904,76, arrondi à 11 905. 11 800 × 20/21 = 11 238,10, arrondi à 11 238. Rien n'a été choisi en regardant la sortie.

La décision de convertir a été prise après l'échec observé, ce qui est inévitable puisque cet échec est l'objet même de R1. Le choix *convertir la charge plutôt que la borne* découle de la définition du 18 nov. : la surcharge y est définie par une bande de V/C, et le nombre de trajets n'en est qu'une réalisation. Trois contrôles montrent que la valeur n'est pas ajustée :

1. **Même marge avant la rupture.** Pour la référence, la première rupture tombe un pas au-dessus du point asserté, à 4 s comme à 5 s : 12 700 / 12 500 = +1,6 % et 12 105 / 11 905 = +1,7 %, la graine 8 étant chaque fois la première à rompre. Une charge choisie pour passer aurait été plus basse que 20/21 ou aurait eu une marge plus large.
2. **Pas de point plus favorable retenu.** Avec les interdictions, le balayage selon la prescription du 18 nov. aurait donné 11 438. Ce point vidange 10/10, mais son V/C atteint 1,107, hors de la bande déclarée. Le point converti, plus bas et dans la bande, est le seul cohérent avec la déclaration.
3. **Le test discrimine toujours.** J'ai fait une mutation dans une copie hors dépôt, avec tL remis à 4 s dans la fixture. Trois tests échouent : `t5_pas_de_blocage_a_demande_nominale` (« permis : hors du domaine de surcharge déclaré : V/C 0,983 »), `charges_t5_converties_a_tl_5s` (4,0 au lieu de 5,0) et les deux tests de `fixture_sync` sur `/signals/lost_time_per_phase_s`. La borne de V/C est donc une vraie assertion, pas une tautologie.

**La demande nominale n'est pas affaiblie.** Elle reste à 9 000 trajets, et son V/C passe de 0,73-0,84 à 0,77-0,88 : la charge relative est plus forte, et les assertions (0 coincé, 0 rotation au rouge, 0 rotation d'anneau, tous arrivés) sont inchangées.

## Bloquants

- Aucun.

## Réserves (à documenter ; à inscrire dans `docs/RESERVES.md`)

- **R1-V1, fragilité du point de surcharge (non bloquante).** 11 905 est à un pas d'une rupture : la graine 8 ne vidange pas à 12 105. La réponse n'est pas monotone : d'après le rapport du sim-engineer, 12 305 vidange 10/10 (je ne l'ai pas relancé). Le phénomène est le même qu'à 4 s (DEC-log du 18 nov., ligne 48). t5 est un point de non-régression, pas un domaine garanti. Il ne doit pas être présenté autrement dans le mémoire.
- **R1-V2, prescription du 18 nov. remplacée (non bloquante).** La règle « plus grand point au pas de 200 où 10/10 vidangent » est remplacée par une conversion à V/C constant. Les deux concordent pour la référence et divergent pour les interdictions (11 438 contre 11 238). La règle de conversion est inscrite au DEC-log par le sim-engineer. La présente signature couvre le point 7 d'ADR-010. Si la règle doit valoir pour tout changement futur de capacité, c'est à PM de la poser dans un ADR (règle 17).
- **R1-V3, oracle de `webster_formule_et_plan` affaibli (non bloquante).** Le test recalcule le cycle attendu avec la même expression que le code, `webster_cycle(...).clamp(...)` : pris isolément, il ne prouve plus le cycle. Il passe d'ailleurs aussi avec la fixture mutée à 4 s. Les valeurs littérales (C = 50 s, g = 20 s) ne sont plus vérifiées que dans `charges_t5_converties_a_tl_5s`. Par ailleurs, la borne basse du cycle n'est plus exercée : à tL = 5 s, C0 = 50 s à 3e-15 près, alors que le cas « 42,5 s ramené à 50 s » était testé avant. Je n'ai trouvé aucun autre test qui exerce C0 < cycle_min strictement.
- **R1-V4, synchronisation avec l'export sautée en CI (non bloquante).** `fixture_alignee_sur_params_exportes` affiche IGNORE et passe vert si `data/processed/params.json` est absent. En CI, seule la comparaison avec `params.toml` protège. Celle-ci repose sur un lecteur TOML minimal (nombres seulement ; tableaux multilignes et tables en ligne ignorés), suffisant pour le fichier actuel.
- **R1-V5, marge nominale étroite (non bloquante).** Le V/C nominal atteint 0,88 (règle « interdits ») pour une borne à 0,9. Toute nouvelle baisse de capacité, par exemple si tL ou s change, fera sortir le nominal de la bande. Il faudra alors convertir la charge selon la même règle, pas élargir la bande.
- **R1-V6, commentaire périmé dans `data/params.toml` (rédaction, PM seul).** La ligne 247 indique encore `# FIXTURE : 4.0`.
- **Hors périmètre, pour mémoire.** tL = 5 s reste « SOURCE À VÉRIFIER » : HCM ch. 19 non lu, l1 et e sont des défauts HCM pris d'une source secondaire. Les tests sont désormais justes pour la valeur verrouillée, mais celle-ci n'a pas de source primaire.

PORTE1-R1 peut être levée : t2 (Webster) et `capacite_au_feu_egale_s_g_sur_c` tournent maintenant à tL = 5 s, et les 21 clés lues par le moteur sont alignées sur `data/params.toml`. Aucune fuite : le diff ne touche ni `data/splits.json` ni aucun fichier de données ; il ne modifie que des tests et la fixture.

## Vérifié par le validator (commandes relancées, chiffres recalculés)

- `cargo fmt --check` : OK. `cargo clippy --locked --all-targets -- -D warnings` : OK. `cargo test --locked` : tout vert. truth : 14 ok et 1 ignoré ; fixture_sync : 3 ok ; paris : 3 ignorés comme avant. Durée : 15,7 s de mur.
- t5 en release : surcharge de référence à 11 905, V/C 1,032 à 1,082 ; interdits à 11 238, 1,022 à 1,083 ; OSM boulevards à 11 238, 1,004 à 1,061 ; 10/10 vidangées partout. Constats : à 11 905, interdits 7/10 et OSM boulevards 10/10 ; 12 286 donne V/C 1,07-1,13 et 10/10 ; 13 333 donne 1,15-1,22 et 2/10 ; 17 143 donne 1,53 et 4 856 arrivés.
- Balayage `balayage_surcharge_grille`, PT_TL ∈ {4, 5} × 3 règles × 5 charges, 300 runs : tableau « avant / après » reproduit (12 500 à 4 s : 1,033-1,089, 10/10 ; à 5 s : 1,085-1,143, 9/10) ; le « 1,107 » de l'échec est celui de la graine 1 ; la graine 8 bloquée à 12 500 a un V/C de 1,104.
- Recalculés : g_eff = 21 / 20 s, capacité 756 / 720 véh/h, rapport 0,9524.
- t1 : 14 000 injectés = 5 501 arrivés + 8 499 en cours. t2 : rapports 1,0000, 1,0000, 1,0271 (tolérance 1,05 inchangée). t3 : 0,1375 à 70 km/h, contre 0,1414 en analytique (relève de PORTE1-R2, ouverte).

## Questions qu'un jury poserait

- Vous avez changé le nombre de véhicules du test après l'avoir vu échouer. En quoi n'est-ce pas un ajustement ?
- Si le V/C a priori ne sépare pas les graines qui tiennent de celles qui bloquent, pourquoi conserver un V/C constant serait-il le bon invariant ?
- Votre test de surcharge casse à 1,7 % au-dessus du point testé. Que garantit-il exactement ?
- Le temps perdu de 5 s vient de défauts HCM non lus. Quelle sensibilité ont vos plans Webster et votre gain final à tL entre 4 et 6 s ?
- Pourquoi la grille synthétique 8 × 8 dirait-elle quelque chose des blocages du réseau parisien réel ?
