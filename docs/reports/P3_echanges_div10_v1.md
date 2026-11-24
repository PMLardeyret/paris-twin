> **REFUSÉ par le validator (24 nov. 2026, `P_chiffres_validation_v1.md` §4)** : la colonne « V1.7 » mélange deux fichiers de demande (SHA 39de0b82 et 8f18e323). Sur la bonne base : entrants ÷9,98 (pas ÷7,6 ni ÷9,5), internes à 8 h ×4,8 (pas ×1,94). Ne pas citer ces chiffres avant un v2 revalidé.

# P3 : pourquoi le calage conjoint N2 v2 divise-t-il les échanges par 10 ? (v1)

Lecture seule des artefacts ; aucun calage, aucun fichier de demande modifié. Verdict : **INDÉTERMINÉ** (penche vers un problème d'identification ; le « signal » n'est ni prouvé ni exclu).

**Paragraphe.** Avec V1.7, la charge statique à vide près des portes (203 stations, jours d'apprentissage) vaut 2,41 fois l'observé à 8 h (230 277 / 95 575) ; N2 v2 la ramène à 0,97 en divisant les entrants par 7,6 à 8 h (58 617 -> 7 701) et par 9,5 sur la journée (492 k -> 51,8 k), tout en multipliant les navettes internes par 4 et la demande interne par 1,96. Ces trois leviers (échanges, navettes A-A, couche interne) produisent la même somme aux stations : le calage ne voit que deux sommes horaires (près, loin) et ne peut pas les séparer. Indices d'identification faible : 20/28 k_p à la borne 0,01 au meilleur score LODO (k_rep 0,013, échanges / 75), k = 0,10 retenu à score équivalent (0,773 contre 0,742), soit un facteur 8 de niveau à score égal ; LODO par porte 38-39 % d'erreur médiane, pas meilleure qu'un facteur unique ; groupe non ajusté 1,5-3 km dégradé de +1,4 % à -14 % à 8 h. Pour un vrai signal : V1.7 sur-estime fortement près des portes (+141 % à 8 h) et les entrants MOBPRO (516 k/jour) ne reposent que sur des navettes déclarées. Mais le moteur donne le sens inverse : avec V1.7+N1 (run A), simulé/observé à 8 h = 0,78 près des portes, 0,51 au milieu, 0,43 loin, 77 % des véhicules encore en route à 20 h. Cette sous-production vient de la congestion et des coincés, pas d'un volume d'entrants : ni le +141 % statique ni le 0,78 dynamique ne mesurent un excès d'entrants. Seule une mesure indépendante des entrées sépare les hypothèses.

| Quantité (8 h, sauf mention) | V1.7 | N2 v2 | Commande / source |
|---|---|---|---|
| Entrants (origine = porte), trajets | 58 617 | 7 701 | script ci-dessous, `demand/provisional_v1.7.parquet`, `..._n2v2.parquet` |
| Sortants, trajets | 14 685 | 1 906 | idem |
| Trajets internes (ni origine ni destination porte) | 37 052 | 71 808 | idem |
| Entrants sur la journée | 492 084 | 51 757 | idem |
| Observé, somme horaire, 203 stations près (apprentissage) | 95 575 | 95 575 | `results/N2v2/N2v2.json` `trajets_reels` |
| Charge statique modèle / observé, près | 2,41 | 0,97 | idem |
| Idem loin (93) / milieu (193) | 0,92 / 1,01 | 1,03 / 0,86 | idem |
| Simulé moteur / observé, près (run A, V1.7+N1 ; B non terminé, non utilisé) | 0,778 | non mesuré | `docs/reports/N3_runs_depart5h_v3.md` (n3_metrics) |
| Idem milieu / loin (run A) | 0,507 / 0,431 | non mesuré | idem |
| k_p à la borne 0,01 (meilleur LODO, lambda = 10) | 20/28 | | `N2v2_validation_v1.md` R1 |
| k_p retenus (lambda = 1e5) | | 0,07 à 0,12 | `N2v2.json` `k_porte` |
| Score LODO (somme des médianes 8 h + 18 h), lambda 10 / 1e5 | | 0,742 / 0,773 | `N2v2.json` `cv_lambda` |

Réserves de lecture. Le « 76 818 entrants à 8 h » du rapport N3 (V1.7+N1) diffère de mon décompte 58 617 sur `provisional_v1.7.parquet` (fichier sans N1 ; non réconcilié ici). Les stations « près » comptent un même trajet plusieurs fois et incluent le trafic interne : entrants (trajets) et somme observée (passages en stations) ne sont pas de même nature, je ne les divise pas l'un par l'autre. Le 0,78 vient d'un seul run, 1 graine, demande provisoire.

**Ce qui trancherait.** (1) Comptage de cordon aux ~35 portes (enquête DRIEAT 2013-2016, ou stations situées sur les bretelles, appariées une à une) : fixe le volume d'entrants indépendamment des navettes internes. (2) Run moteur V1.7 vs N2 v2 sur les mêmes stations, avec un moteur non saturé (coincés < 1 %), pour que simulé/observé ne dépende plus de la congestion. (3) Test de l'appariement station-arête près des portes et de l'hypothèse « tout-ou-rien concentre la charge » (R7, non testée).

## Reproduction
Depuis la racine du dépôt : `python -X utf8 -I <script>`, avec le script `C:\Users\pierr\AppData\Local\Temp\claude\799d6b8fdacb35d8\63b181dd-6918-4861-95b0-3a5d89bc7112\scratchpad\p3.py` (hors dépôt ; à versionner dans `tools/` si PM le souhaite). Il compte `origin_zone`/`dest_zone` commençant par `P`, heure = `depart_s // 3600`, lit les parquets `demand/` et `results/N2v2/N2v2.json`. Ratios loin/milieu = 1 + `ecart_rel` de `trajets_reels` (8 h).
