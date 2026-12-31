# S10 validation v2 : seconde relecture de la méthode du protocole v3 du GO final (S10_protocole_go_v3_v2)

31 déc. 2026, validator. Objet : `docs/reports/S10_protocole_go_v3_v2.md` (commit 2249d9b), avec `docs/reports/S10_sources_v1.md`. Première relecture : `S10_validation_v1.md`. Méthode seule : aucun run, aucun estimateur, aucun pytest. J'ai seulement recompté des heures et des classes d'occupation, sans calculer d'enveloppe, sur les stations et jours de calage admis par `splits_guard`. Non lus : GO v2, toute donnée tenue, fichiers verrouillés. `main` contient bien `nuit-29dec` (5686d40) ; `git grep` n'y trouve aucune option `--virtual-loops`.

```
VERDICT : REFUSÉ
```
Les neuf bloquants de la v1 sont levés comme demandé. Quatre nouveaux points bloquent encore, nés des corrections ou des chiffres recomptés. Chacun se corrige en une ou deux phrases ; la relecture suivante ne portera que sur eux. Ces points ne changent pas les spécifications de E6, E1 et P1 à P4 (le filtre de population de P2 est un paramètre) : le **codage et les tests sur données synthétiques (§ 10.1 point 2) peuvent commencer**. Aucun estimateur ne tourne sur données réelles avant la signature.

## Les neuf bloquants de la v1

| v1 | Levé ? | Où je l'ai vérifié |
|---|---|---|
| B1 φ_e ≤ 1/γ_e | oui | § 3.2 pt 6, § 3.3 (φ_g ≤ 1), § 12.1 ; variante 1/γ_e au § 13 |
| B2 convergences | oui | § 3.2 pt 2 (un successeur **et** un prédécesseur, demi-tours exclus) ; cinq cas publiés ; test en P2 |
| B3 plafond Q_e dans C | oui | § 5.3 : b_e, statut « limitée par la capacité », flux prévu = flux injecté ; même règle au § 5.6 ; test en P4 |
| B4 ū avant A | oui, sauf N2 | § 0, § 10.1 pt 3 avant pt 4, § 6 « fixé avant A » ; φ calculés une seule fois (§ 3.2 pt 8) |
| B5 effectifs | oui | tous recomptés et retrouvés à l'identique (ci-dessous) ; « μ attendu » retiré (§ 5.3) |
| B6 passes | oui | § 10.2 : L1 puis L2, ordre fixe, déclenchés par V3a à V3d seulement ; première passe saine retenue ; § 7 sans déclencheur ; L3 à L5 en sensibilités |
| B7 décision 1 d'ADR-012 | oui, sauf N3 | τ_g et ρ_g testés avec la même règle (§ 10.4) ; étiquettes (§ 10.4, 11.3, 12.3) ; l_eff étiqueté « hypothèse d'auteurs » (source lue, S10_sources pt 1a) ; φ_e = donnée par arête (§ 3.2 pt 9) |
| B8 tests | oui | E1 (≤ 1 véh/h/voie ou ≤ 1 %, φ ∈ {0,15 ; 0,30 ; 1}, stockage), Webster à φ = 0,3 sans tolérance élargie, V3d à 1 et 20 fils options actives, E2 avec λ_e < 1 |
| B9 tenues | oui | 13 liées exclues avec arrêt si leur nombre n'est pas 13 ; sortie en agrégats, test sur synthétique sans identifiant de série ; irréversibilité écrite ; D2 par ADR |

## Bloquants restants (correction exacte attendue)

**S10-N1. Une décision de PM peut encore arriver après la lecture des chiffres qu'elle change.** Le § 10.1 pt 1 dit « sans ADR, les versions par défaut s'exécutent », mais rien n'interdit à un ADR tardif de changer le calcul principal. Le § 3.3 l'autorise même pour D3 : « si PM décide l'écrêtage avant le gel candidat, c'est la variante qui devient principale ». Or le gel candidat vient après A (pt 4), donc après la lecture des φ_g. C'est le choix après lecture de mon point (a) de la v1, rouvert par la structure D1 à D6.
*Correction* : une échéance par décision, chacune avant la première étape sur données qu'elle touche. Une décision manquée laisse le défaut définitif pour le GO v3 :
- D3, D4 (partie A0) et la constante uvp des 2RM (ex-Q8) : avant le pt 3 (ū, puis A) ;
- D1 : avant le pt 6 (C) ;
- D4 (partie passes) : avant le gel candidat ;
- D2 : avant le gel final ;
- D5 : avant le run GO ;
- D6 : au 10 janv. (déjà écrit).
Supprimer la phrase du § 3.3 citée ci-dessus.

**S10-N2. « ū = 1 si D est coupé » contredit « φ calculés une seule fois ».** Les φ sont calculés les 6 et 7 janv. avec ū (§ 3.2 pt 4) ; E4 ne peut être coupé que le 10 janv. (§ 14). Après la coupe, il faudrait soit recalculer les φ (interdit par le § 3.2 pt 8), soit garder des φ en uvp dans un moteur qui compte chaque véhicule pour 1 uvp. Les capacités seraient alors décalées d'un facteur ū (environ 4 %), sans que ce soit écrit.
*Correction* : écrire maintenant la règle déterministe appliquée si D est coupé (par exemple, conversion unique et déclarée des φ par 1/ū), ou décider le sort de D avant le pt 4. Même règle pour ū si les uvp recopiées par PM diffèrent du tableau du § 6 : contrôle au gel (ū recalculé à partir de `params.json` = ū utilisé dans A, sinon arrêt).

**S10-N3. La recopie des constantes contredit le gel.**
- Le § 10.1 pt 7 fait recopier les constantes par PM avant le gel candidat.
- Le § 12.3 ne propose `[offre_v3]` qu'« après la vérification sur stations tenues », qui a lieu après le gel final (§ 10.4).
- Le § 10.3 gèle le fichier de paramètres verrouillé. Une recopie après le gel classerait le run GO en SENSIBILITÉ, ou pousserait à regeler après avoir lu les tenues.
*Correction* : une seule recopie, au pt 7, avant le gel candidat. Les étiquettes du § 10.4 ne vont que dans `docs/params_proposal.toml` et dans l'en-tête du rapport GO. Le fichier verrouillé n'est plus modifié après le gel final.

**S10-N4. Les stations de bordure dans la population de A3 : un ajout à ADR-012 qui fait basculer un seuil, et que PM n'a pas tranché.** C'était ma réserve R7. Le recomptage de la v2, que j'ai refait, montre que G3 compte 30 séries estimables avec la bordure et 29 sans : la bordure décide si G3 atteint `KM_N_MIN` = 30. Le choix a donc été fait en connaissant un effectif qui fait basculer une règle. Il n'est pas dans D1 à D6 : le § 15 ne le soumet pas à PM et le § 1 le déclare seulement comme ajout.
*Correction* : en principal, A3 (Kaplan-Meier, τ_g, ρ_g, π_{g,h}) porte sur les séries de calage seules, à la lettre d'ADR-012 ; « avec bordure » devient la sensibilité. Ou bien l'ajout entre dans D4 avec ce défaut-là. L'usage des séries de bordure en A2 (capacité propre des arêtes d'entrée observées) est aussi un ajout : à lister dans D4, avec son défaut écrit.

## Réserves (à inscrire dans `docs/RESERVES.md`)
- **S10-R1** (bloquante pour la porte de 4.1) et **S10-R4** (bloquante pour l'étape 7, D5) restent ouvertes, traitées comme demandé (§ 3.1 pt 5, § 3.2 pt 10, § 10.5, § 11.3).
- **AUD-R4, requalifiée par moi.** Elle ne bloque plus le § 10.1 pt 4 ; elle reste bloquante jusqu'au gel candidat. Sa levée (ĉ_g × τ_g / 3 600 entre 10 et 18 %) est acquise **par construction** de l'équation de mesure : τ et ĉ viennent tous deux des données, et la dynamique du moteur n'est pas changée. Le rapport doit l'écrire ainsi, ce qui suppose aussi T3bis vert. S7-R : absorbée par A (ADR-012), à fermer au gel candidat.
- **μ̂ de C1 est estimé sans le plafond** (δ = 1). S'il est biaisé vers le haut, b_e l'est aussi, et des entrées sont alors déclarées « limitées par la capacité » à tort. La publication de la part des cellules où le plafond mord le rend visible ; à commenter dans S12.
- **Repère Natterer (§ 3.3, § 12.1)** : 357 à 395 est une capacité de diagramme de réseau (moyenne par voie-km d'une zone), pas une capacité d'approche ; l'unité est ambiguë dans la source. L'écrire « non comparable directement ».
- **Sans D2**, ĉ_g, τ_g et ρ_g ne sont pas sourcés au sens d'ADR-012 décision 1 et de la règle 1. La mention le dit : le rapport GO doit dire « non sourcé », pas seulement « non vérifié ».
- **§ 10.5** : transférer μ̂ revient à supposer que le déficit de l'a priori est le même dans l'espace. À étiqueter comme hypothèse.
- **Calendrier serré, mais cohérent** : 50 h-cœur (recalculé), E3 part de zéro avec une coupe au 8 janv., et A tombe les 6 et 7 janv., juste avant l'outline du 11.

## Ajouts non demandés (§ 16 pt 10)
- **§ 5.6** (C sans D1) : accepté. C'est la doctrine telle qu'écrite (±30 %, marges seules) ; attendu : beaucoup d'entrées aux bornes, et le rapport le dira.
- **§ 10.5** (transfert) : accepté comme proposition soumise à D5 ; la distinction entre transfert et « méthode rejouée = recalage » est juste.
- **Arrêt des passes au 14 janv.** : accepté (plus prudent).
- **Sensibilité « occupation de file à 1,0 »** : acceptée (post-traitement, sans verdict, borne naturelle du plafond 0,73).
- **Repère Natterer** : accepté sous la réserve ci-dessus.
- **Sensibilités ajoutées** (−10 %, 1548 saturante, A3 sans bordure, γ reconstruit, 1/γ_e) : 16 runs comptés, 32 h-cœur ✔.

## Exécution « par défaut » en attendant les ADR
Une fois N1 à N4 corrigés, oui : la version par défaut est complète et exécutable. Elle comprend :
- C du § 5.6 ;
- aucune lecture des tenues, constantes étiquetées « non sourcées / non vérifiées » ;
- voies inchangées, une seule passe ;
- φ_g estimé et gardé, variante à 0,44 obligatoire ;
- D non coupé ;
- verdict sur les 27 séries.

Ne peuvent pas démarrer sans ADR :
- la lecture des tenues (D2 ; P6 peut être codé, pas exécuté) ;
- A0 et les passes 2 et 3 (D4) ;
- C avec μ, ρ_h et δ_I (D1 ; E5 peut être codé, il ne sert qu'avec D1) ;
- la coupe de E4 (D6) ;
- l'étape 7 (D5).
Après son échéance (N1), un ADR ne peut plus changer le principal du GO v3 ; il ne peut ouvrir qu'une sensibilité.

## Vérifié par moi
- **Recomptage B5**, refait sur `sensor_edges_v4` et `doublons_k3_paires_v4`, par `offre_calage.charger` et `nuage`, en ne comptant que les heures et les classes d'au moins 5 heures (sans enveloppe) :
  - 62 jours, 724 stations, 496 séries (489 de calage, 7 de bordure) ✔ ;
  - 368 estimables (364 de calage, 4 de bordure) ✔ ;
  - population : 118 / 112 / 42 séries ; estimables 85 / 92 / 30 ; de calage seul 83 / 92 / 29 ; dans le secteur 5 / 8 / 7 ✔ ;
  - G3 = tertiary 21 + residential 9 ✔ ;
  - hors population : 104 séries à plus de 30 km/h et 120 non homogènes, total 496 ✔ ;
  - secteur noté : 33 séries, 25 estimables ✔.
- **Sorties** : 3654 / 550 (sans `k`) et 21185 / 4980 ; residential 16 avec l'arête `entree_sortie` ✔ (repris de ma v1).
- **Budget** : 50 h-cœur = 4 + 0,5 + 2 + 1 + 2 + 4 + 0,5 + 2 + 32 + 2 ✔ ; 16 sensibilités par run ✔.
- **Sources** (S10_sources_v1) : les étiquettes du protocole (hypothèse d'auteurs, règle interne pour ±30 %, TAG non cité, van non sourcé, Kaplan-Meier contesté) concordent avec les statuts de S10_sources ✔. Je n'ai rouvert aucune page de source.
- **Non vérifié** : empreinte du fichier de splits (le hook bloque) ; contenu du GO v2 (interdit).

## Questions qu'un jury poserait
- Vos décisions de méthode ont-elles toutes été prises avant de voir les capacités estimées ? Montrez les dates des ADR et celles des calculs.
- Pourquoi des séries de bordure, qui sont des entrées imposées, entrent-elles dans l'estimation de la capacité de classe ?
- L'occupation critique du modèle est-elle une propriété du moteur ou de l'équation de mesure calée sur les boucles ?
