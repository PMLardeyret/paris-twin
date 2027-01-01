# État du projet — 2027-01-01
Jalon courant : phase 2, sprint [P-sens] (ADR-012) : protocole v3 du GO final. **GO v2 gelé lancé pour mémoire : NO-GO** (`docs/reports/GO_provisoire_v2.md`).
Prochaine échéance : 5 janv. 2027 — décisions D3, D4a, D6, D7 de PM et options moteur E6, E1 ; 11 janv. — outline ; 13 janv. — gel candidat ; 19 janv. — GO / NO-GO final.

## Fait depuis le dernier point
- ADR-012 et ADR-013 consignés ; **méthode du protocole v3 signée avec réserves** (S10_protocole_go_v3_v3, S10_validation_v3), avant tout calcul.
- GO v2 gelé lancé pour mémoire : NO-GO, signé avec réserves.
- Moteur : E6, E1, E3, E3b, E2 codés et relus (V3_moteur_validation_v1) ; défaut d'arrondi aux feux prouvé, correctif tranché par le validator (V3_moteur_validation_v2).
- `nuit-29dec` fusionnée sans les correctifs de l'étape 4.

## En cours (agent, tâche, attendu le)
- sim-engineer : correctif MOTEUR-R1, test de référence, rejeu de S2_go (ancienne et nouvelle empreintes), test de Webster de l'AG refait, 4 janv.
- Ensuite : effet sur les chiffres du GO v1 (`calib_report`), puis E5, E4, modules P1 à P7 sur données synthétiques.

## Bloqué
- Tout calcul sur données du protocole v3 attend le correctif du moteur MOTEUR-R1 (test de référence vert et commité, nouvelle empreinte de S2_go consignée ; ADR-013 p.9). Toute optimisation attend en plus le test de Webster de l'AG refait.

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
- Aucune (D1 à D4, D6, D7 et MOTEUR-R1 tranchées le 1er janv., ADR-013).

## Risques actifs
- Si le secteur se bloque avec les capacités calées et que l'option anti-blocage ne suffit pas, il n'y a pas de GO v3 le 19 janv.
- Les réglages B (sorties) et C (entrées) utilisent les comptages qui servent aux critères du GO : le GO v3 sera « dans l'échantillon » (dit dans le rapport).
- Seules 2 des 38 sorties portent une série de calage : B repose surtout sur une règle par classe.
- L'option « boucle virtuelle » (E3) part de zéro et ne peut pas être coupée ; gel candidat au plus tard le 13 janv.
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
