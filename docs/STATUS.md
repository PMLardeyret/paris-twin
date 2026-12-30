# État du projet — 2026-12-29
Jalon courant : phase 2 (ADR-009). **GO provisoire livré : NO-GO** (`docs/reports/GO_provisoire_v1.md`).
Prochaine échéance : 11 janv. 2027 — outline ; 8 janv. — GO_provisoire_v2 ; 19 janv. — GO / NO-GO final.

## Fait depuis le dernier point
- Protocole GO v2 gelé (ADR-010 p.24-29), verrouillé dans le code et signé avec réserves (S6_validation_v2, commit e2c44c7).

## En cours (agent, tâche, attendu le)
- Run GO v2 : à lancer le 4 janv. (avec 2.3 seulement si les fichiers sont là au 1er janv.), rapport au plus tard le 8.

- Rapport GO v2 : écrire la limite sur l'incertitude de demande (ADR-010 p.42).
- Après le run : fusion de `nuit-29dec` sans les correctifs de l'étape 4 (p.41).

## Bloqué
- Rien. 2.3 entre dans le run du 4 janv. seulement si les fichiers synpop sont là au 1er janv. (ADR-010 p.36).

## À faire par PM (100 % humain)
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] Commentaire « FIXTURE : 4.0 » périmé dans les paramètres (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS
- [ ] Facultatif, avant le 1er janv. : déposer `trips.gpkg` et `meta.json` dans `data/raw/synpop_idf_horl_balac_2021/`
- [ ] Après le run GO v2 : recopier le bloc BPR dans le fichier de paramètres

## Décisions attendues de PM
- Aucune.

## Risques actifs
- Secteur saturé à l'observé, fluide au simulé : la demande seule ne suffira pas pour les états.
- NO-GO final probable sans demande meilleure : une correction bornée à +30 % porterait M/C médian à 0,71 au mieux.
- Offre du secteur non limitante : le test juge la demande (S2E-R1).
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
