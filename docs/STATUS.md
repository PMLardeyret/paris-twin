# État du projet — 2027-01-01
Jalon courant : phase 2, sprint [P-sens] (ADR-012) : protocole v3 du GO final. **GO v2 gelé lancé pour mémoire : NO-GO** (`docs/reports/GO_provisoire_v2.md`).
Prochaine échéance : 5 janv. 2027 — décisions D3, D4a, D6, D7 de PM et options moteur E6, E1 ; 11 janv. — outline ; 13 janv. — gel candidat ; 19 janv. — GO / NO-GO final.

## Fait depuis le dernier point
- ADR-012 consigné (simulation qui fait sens, règle 1 clarifiée).
- GO v2 gelé lancé tel quel : NO-GO (somme horaire −34 à −38 % par heure de pointe, GEH < 5 : 20,0 %), signé avec réserves (GO_v2_validation_v1) ; mesure `proxy_stock` retirée (fausse).
- Méthode du protocole v3 écrite avant tout calcul (S10_protocole_go_v3_v2), sources vérifiées en partie (S10_sources_v1).
- `nuit-29dec` fusionnée sans les correctifs de l'étape 4 (ADR-010 p.41), CI verte.

## En cours (agent, tâche, attendu le)
- sim-engineer : E6 et E1 codés (1er janv.), non-régression bit à bit tenue ; **un test de vérité en échec** (Webster à capacité réduite, réserve bloquante E1-R1) : diagnostic, puis E3 (boucle virtuelle), 8 janv.

## Bloqué
- **Méthode v3 refusée deux fois par le validator** (S10_validation_v1 : 9 bloquants, levés ; S10_validation_v2 : 4 nouveaux, N1 à N4, courts). Remonté à PM. La v3 de la méthode sera écrite avec les réponses de PM ci-dessous, puis relue sur ces seuls points. Aucun calcul sur données avant signature.

## À faire par PM (100 % humain)
- [ ] Répondre aux 7 décisions ci-dessous (oui / non), les quatre premières avant le 5 janv.
- [ ] Constantes : UNE seule recopie dans le fichier de paramètres, au gel candidat (vers le 10-11 janv.) : bloc BPR + constantes v3 de `docs/params_proposal.toml`. Rien à recopier avant.
- [ ] Relance DVD du 22 déc. : envoyée ? réponse ? sinon CADA
- [ ] `sudo apt install unzip`
- [ ] Commentaire « FIXTURE : 4.0 » périmé dans les paramètres (R1-V6)
- [ ] Fiche V1.3 : 10 appariements (1.a)
- [ ] AI_LOG : colonne PM ; rapports du tuteur du 18 nov.
- [ ] Page pour le directeur ; outline (11 janv.)
- [ ] Sauvegarde de `data/` hors du NAS

## Décisions attendues de PM
Passé l'échéance, la colonne « sans réponse » devient définitive pour le GO v3 (exigence du validator, N1).

| # | Décision | Avis | Sans réponse | Avant le |
|---|---|---|---|---|
| D3 | Capacité calée « bornée » : jamais au-dessus de la capacité théorique ; pas de plancher (sous 0,44, bas de la fourchette Cerema, on garde la valeur estimée, avec alerte et variante à 0,44 publiée) | oui | idem | 5 janv. |
| D4a | Retirer du nombre de voies les voies réservées (bus, vélo) d'après OSM, avant le calage | oui | voies inchangées | 5 janv. |
| D6 | Si le moteur est en retard au 10 janv., renoncer à la lecture de la classe des véhicules (point D) pour le GO v3 | oui | D gardé, le gel glisse | 5 janv. |
| D7 | Deux-roues motorisés à 0,5 voiture (Cerema 2016), 0,3 en variante (Certu 2010) | oui | idem | 5 janv. |
| D1 | Entrées sans capteur : niveau global libre, au-delà de ±30 % autour de l'a priori, profil horaire tiré des entrées observées | oui | marges à ±30 % de l'a priori (a priori à 0,64 de l'observé : niveau non corrigé) | 8 janv. |
| D4b | Au plus 2 passes correctives, seulement si le moteur se bloque ou perd des véhicules, sans choix sur le résultat | oui | une seule passe | 11 janv. |
| D2 | Lecture unique, en moyennes par groupe, des stations tenues hors secteur (13 stations liées exclues), jours de calage, pour vérifier l'offre ; GO prononcé même en cas d'échec, avec réserve | oui | pas de lecture ; constantes « non vérifiées hors échantillon » | 14 janv. |

D5 (ce qui est figé dans le transfert à Concorde-Opéra, S10 v2 § 10.5) : sans effet sur le GO, à trancher avant l'étape 7.

## Risques actifs
- Si le secteur se bloque avec les capacités calées et que l'option anti-blocage ne suffit pas, il n'y a pas de GO v3 le 19 janv.
- Les réglages B (sorties) et C (entrées) utilisent les comptages qui servent aux critères du GO : le GO v3 sera « dans l'échantillon » (dit dans le rapport).
- Seules 2 des 38 sorties portent une série de calage : B repose surtout sur une règle par classe.
- L'option « boucle virtuelle » (E3) part de zéro et ne peut pas être coupée ; gel candidat au plus tard le 13 janv.
- Plans de feux : référence synthétique tant que la Ville ne répond pas.
