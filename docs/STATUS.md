# État du projet — 2026-12-28
Jalon courant : phase 2 (ADR-009). **GO provisoire livré : NO-GO** (`docs/reports/GO_provisoire_v1.md`).
Prochaine échéance : 11 janv. 2027 — outline ; 19 janv. 2027 — GO / NO-GO final.

## Fait depuis le dernier point
- Demande nettoyée (doublons, jumelles), V-R2 levée ; bordure observée (2.2) ; feux de référence (2.1) ; verdict GO dans `calib_report` ; proposition d'offre non appliquée.
- Run officiel 10 graines : somme horaire −41 à −42 % (seuil 10 %) ; GEH < 5 : 19,4 % (seuil 55 %). Chiffres recalculés par le validator. Aucun réglage après lecture.
- Diagnostic : la demande a priori charge trop peu le secteur (M/C médian 0,54) ; l'offre ne limite rien (v/c médian 0,08).

## En cours (agent, tâche, attendu le)
- Rien ne tourne.

## Bloqué
- Nouveau chiffre de GO : GO-V-B1 (doublon 1306/1308), GO-V-B2 (28 séries pour 29), GO-V-B4 (conséquence d'un NO-GO).

## À faire par PM (100 % humain)
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] Commentaire « FIXTURE : 4.0 » périmé dans les paramètres (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS

## Décisions attendues de PM
- Séries notées : 27 au lieu de 29 (6743 sans donnée, 1308 doublon) ?
- Conséquence d'un NO-GO au 19 janv.
- Tâche 2.3 (population synthétique publiée, licence à vérifier) : autorisée ?
- Plancher piéton dans les feux de référence.
- Ratifier la règle de bordure (S2-1).

## Risques actifs
- NO-GO final probable sans demande meilleure : une correction bornée à +30 % porterait M/C médian à 0,71 au mieux.
- Offre du secteur non limitante : le test juge la demande (S2E-R1).
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
