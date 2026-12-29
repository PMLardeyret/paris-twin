# S6 : validation du protocole gelé du GO v2, avant le run (v1)

*Recopié (condensé, chiffres inchangés) par le project-manager depuis le compte rendu du validator.*

29 déc. 2026, validator. Commit 57bcfdf. Ni le run GO ni `calib_report` lancés, aucune métrique GO lue.

VERDICT : **REFUSÉ** (rejeu non autorisé en l'état).

## Bloquants
- **V6-B1.** Le verdict GO ne contrôle ni la demande (`trips_sha256`), ni l'affectation (`static_assign`, α, β), ni le nombre de graines, ni `drain_h` ; `--demande` lève l'épingle implicite sur `provisional.parquet` : une variante recevrait un verdict officiel.
- **V6-B2.** Comparaison des états (p.27) sans métrique, périmètre ni occupation définis.
- **V6-B3.** GO-V-B1 et GO-V-B2 sans levée inscrite (réglées au fond par ADR-010 p.16) ; S5-B4 caduque (p.27).

S5-B3 : LEVÉ. S5-B2 : NON LEVÉ (B1, B2).

## Réserves
- V6-R1. « Voué à l'échec » contredit par S5-R2 : « toujours fluide » obtient 76,2 %, au-dessus de 2/3 ; l'échec porte sur les heures non fluides.
- V6-R2. Réponse à la condition p.24 à ratifier par PM ; citation à préciser : `lanes` dépasse l'OSM d'avant V1.2c sur 19 arêtes, BD TOPO diffère d'OSM sur 31 des 75 appariées ; voies de bus/stationnement : cause candidate non prouvée.
- V6-R3. BPR hors `params.toml` ; texte par défaut de `--bpr-source` dit « NON signées ».
- V6-R4. `verif_demande_tenues` accepte `bordure_seule` pour tout run (`calib_report` exige `termine`).
- V6-R5. Contrôle de reproduction de la bordure sans commande ni conséquence ; SHA tronqués ; commit non cité.
- V6-R6. Stations de bordure : 7 au vérificateur, 6 transmises, non expliqué.
- V6-R7. S3-3 (1559) encore ouverte (voir S5_1559_v1).
- V6-R8. « Rien n'est commité » faux.

## Vérifié par le validator
15 SHA identiques ; cargo test 99 OK, clippy propre ; pytest 414 OK, 2 ignorés ; ruff OK ; V-R2 bordure CONFORME ; témoin `--border-only` identique à S5_eq ; 1 383 314 trajets, facteur 1,2550, 15/15 heures convergées.
