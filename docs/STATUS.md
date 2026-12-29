# État du projet — 2026-12-29
Jalon courant : phase 2 (ADR-009). **GO provisoire livré : NO-GO** (`docs/reports/GO_provisoire_v1.md`).
Prochaine échéance : 11 janv. 2027 — outline ; 8 janv. — GO_provisoire_v2 ; 19 janv. — GO / NO-GO final.

## Fait depuis le dernier point
- 27 séries, plancher piéton, demande déterministe (signés, S4_validation_v1).
- 2.4 couches, affectation statique à l'équilibre, audit de l'offre, 1559, diagnostic du blocage de Paris.

## En cours (agent, tâche, attendu le)
- Rien ne tourne.

## Bloqué
- Rejeu GO v2 : REFUSÉ en l'état (S5_validation_v1 ; protocole à geler, coefficients BPR non signés).
- 2.3 : fichiers de la population synthétique à déposer.

## À faire par PM (100 % humain)
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] Commentaire « FIXTURE : 4.0 » périmé dans les paramètres (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS
- [ ] Déposer `trips.gpkg` et `meta.json` dans `data/raw/synpop_idf_horl_balac_2021/`

## Décisions attendues de PM
- Geler le GO v2 (mêmes seuils, 27 séries, plans avec plancher, couches centrales).
- Signer les coefficients BPR ; garder Rivoli ; un seul test au 19 janv. ; blocage de Paris après le 19 janv.

## Risques actifs
- Secteur saturé à l'observé, fluide au simulé : la demande seule ne suffira pas pour les états.
- NO-GO final probable sans demande meilleure : une correction bornée à +30 % porterait M/C médian à 0,71 au mieux.
- Offre du secteur non limitante : le test juge la demande (S2E-R1).
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
