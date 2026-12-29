# S6 : validation du protocole gelé du GO v2, avant le run (v2)

*Recopié (condensé, chiffres inchangés) par le project-manager depuis le compte rendu du validator.*

29 déc. 2026, validator. Commit e2c44c7. Ni le run GO ni `calib_report` sur un run réel lancés, aucune métrique GO lue.

VERDICT : **SIGNÉ AVEC RÉSERVES** (rejeu autorisé, condition C1).

C1. Inscrire le commit e2c44c7 au § 0 de S6_protocole_go_v2_v2 avant le run ; run et `calib_report` depuis ce commit.

Levés : V6-B1 (verdict SENSIBILITÉ si demande, affectation, graines ou `drain_h` hors protocole), V6-B2 (§ 1bis, sans effet sur le verdict), V6-B3, S5-B2, V6-R1, R5, R8.

## Réserves
- V7-R1. `--sa-rel-gap`, `--sa-max-iter`, `--redraw`, `--uturns-*` rattrapées seulement par le § 4bis ; `--min-storage`, `--no-block-box`, `cycle_stuck` non contrôlés. Au relu du run : vérifier dans `provenance_demande.json` redraw faux, `min_storage_veh` égal à la valeur officielle, `no_block_box` faux, `rel_gap` 1e-3, `max_iterations` 100 (rattaché à GO-R).
- V7-R2. États simulés = occupation moyenne sur l'arête, biaisée à la baisse contre une boucle en file ; le mémoire doit le dire.
- V7-R3. Une exception dans `etats_information` empêcherait la publication du rapport.
- V7-R4. La 7e station de bordure reste non identifiée.
- Restent ouvertes : V6-R2 (ratification PM), R3, R4, R7, GO-R.

## Vérifié
15 SHA identiques ; 11 fichiers de bordure OK ; aucun fichier `engine/` modifié depuis 57bcfdf ; pytest 428 OK, 2 ignorés ; ruff propre.
