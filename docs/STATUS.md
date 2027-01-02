# État du projet — 2027-01-01
Jalon courant : phase 2, sprint [P-sens] (ADR-012) : protocole v3 du GO final. **GO v2 gelé lancé pour mémoire : NO-GO** (`docs/reports/GO_provisoire_v2.md`).
Prochaine échéance : 5 janv. 2027 — décisions D3, D4a, D6, D7 de PM et options moteur E6, E1 ; 11 janv. — outline ; 13 janv. — gel candidat ; 19 janv. — GO / NO-GO final.

## Fait depuis le dernier point
- Méthode du protocole v3 signée avec réserves (1er janv.) ; correctif MOTEUR-R1 appliqué, S2_go = `03a75630…`, NO-GO v1 inchangé.
- Pipeline : P1 (voies générales, fichier v2 signé après correction des voies à contresens), P2, P3, outil de ū, P4 codés ; moteur : E5 et audit des feux avec les plans du run.
- § 10.1 pt 3 fait (2 janv., EXP-027) : a priori identique à S6, ū = 0,968458566319.

## En cours (agent, tâche, attendu le)
- calibration-scientist : § 10.1 pts 4 et 5 (offre A, sorties B), une seule exécution sur le calage, 2 janv.
- calibration-scientist : P4 corrigé selon `S10_ajout_entrees_v2.md`, sur données synthétiques, 3 janv.
- Ensuite : validator (5 séries de A refaites à la main ; code et tests de P4) ; sim-engineer : E4 (coupé s'il n'est pas vert le 10 janv.).

## Bloqué
- Calcul des entrées (C, § 10.1 pt 6) : attend la signature de PM sur l'ajout au § 5.2 et § 5.5 (ENT-B1, ENT-B2), puis P4 corrigé et relu.
- Toute optimisation : E1-R1 (porte de 4.1).

## À faire par PM (100 % humain)
- [ ] Constantes : UNE seule recopie dans le fichier de paramètres, au gel candidat (vers le 10-11 janv.) : bloc BPR + constantes v3 de `docs/params_proposal.toml`. Rien à recopier avant.
- [ ] D5 (transfert à Concorde-Opéra, S10 v3 § 10.5) : avant l'étape 7.
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] Commentaire « FIXTURE : 4.0 » périmé dans les paramètres (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS

## Décisions attendues de PM
- **Signer l'ajout daté au protocole v3** (`docs/reports/S10_ajout_entrees_v2.md`, relu par le validator) : définition unique du flux d'une entrée (§ 5.2) et portée du contrôle par la largeur de chaussée (§ 5.5). Oui ou non ; à consigner dans ADR-014. Bloque seulement le calcul des entrées.

## Risques actifs
- Si le secteur se bloque avec les capacités calées et que l'option anti-blocage ne suffit pas, il n'y a pas de GO v3 le 19 janv.
- Les réglages B (sorties) et C (entrées) utilisent les comptages qui servent aux critères du GO : le GO v3 sera « dans l'échantillon » (dit dans le rapport).
- Seules 2 des 38 sorties portent une série de calage : B repose surtout sur une règle par classe.
- L'option « boucle virtuelle » (E3) part de zéro et ne peut pas être coupée ; gel candidat au plus tard le 13 janv.
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
