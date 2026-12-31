# ADR-012 : une simulation qui fait sens, protocole v3 du GO final (décision PM, [P-sens], 31 déc. 2026)

## Contexte
Diagnostic du tuteur, à partir de S5_offre_audit_v1, S7_capacite_v1 et S3_deficit_v2 :
1. capacité du modèle d'environ 1 460 véh/h/voie au g/C moyen, contre 200-620 véh/h/voie observés sur les séries qui saturent ;
2. bouchons observés à faible débit (v/c médian 0,21 en saturé, 0,13 en bloqué) : remontées de file et frictions absentes du moteur ;
3. sorties du secteur qui se vident librement (`border.rs`) ;
4. entrées a priori à 0,64 de l'observé.

PM veut d'abord une simulation qui fasse sens.

## Décisions
1. **Clarification de la règle 1 (« aucun chiffre sans source »).** Une constante calée sur les stations et les jours de calage, par une méthode écrite et commitée avant tout calcul, vérifiée sur les stations tenues à l'écart, est **sourcée par les données**. C'est l'étape 2.6 (calage de l'offre), pas un réglage après lecture. Les bornes de la littérature servent de garde-fou, pas de valeur imposée.
2. **Protocole v3 du GO final (19 janv.)** : méthode commitée et **signée par le validator AVANT tout run**.
   - **A. Offre calée sur les observations.** Diagramme fondamental par série de calage (débit contre occupation, jours de calage) : capacité par voie et occupation critique. Application aux arêtes qui contrôlent ces séries. Pour les autres arêtes du secteur : un multiplicateur de capacité par classe de voie, estimé sur ces séries, borné. Équivalence entre l'occupation simulée et celle d'une boucle (longueur effective sourcée), et occupation calculée à la position du capteur (milieu de la rue en principal).
   - **B. Remontée de file depuis l'aval.** Plafonner les sorties du secteur (`ExitCaps` existe déjà, P4) à partir des sorties observées, et d'une règle par classe ailleurs.
   - **C. Entrées sans capteur.** Estimer leurs flux par moindres carrés bornés, à partir des comptages intérieurs des stations de calage (jamais des stations tenues), à la place de l'a priori. Écart à l'a priori publié.
   - **D. Couches de véhicules.** Le moteur doit lire la classe (équivalents voiture particulière sourcés), sinon les couches ne servent à rien.
3. **Contrôle de vraisemblance AVANT le GO** : part des heures non fluides simulées contre observées, aux bons endroits (rappel, fausses alarmes), sur les jours de calage.
4. **GO v2 gelé : lancé tel quel, pour mémoire** (un seul run), sans en attendre de résultat utile.
5. **Population synthétique** : utile ensuite, pas bloquante pour A à D.
6. Conception de A à D avec le modèle le plus fort disponible, exécution ensuite. Résumé de 10 lignes au plus poussé chaque soir.

## Conséquences
- Remplace ADR-010 p.33 (« pas de protocole v3 maintenant ») et p.36 (run du 4 janv.) : le run GO v2 part le 31 déc., sans 2.3.
- ADR-010 p.24 (« aucune correction d'offre ») ne vaut plus que pour le GO v2.
- La remesure des pistes capacité sur la configuration v2 (ADR-010 p.33-34) est absorbée par A (choix du project-manager, à infirmer par PM s'il la veut à part).
- Les seuils du GO (ADR-009, ADR-010 p.16 et 24) ne changent pas par cet ADR. Le contrôle de vraisemblance n'est pas un critère tant que PM ne lui a pas fixé de seuil par ADR (règle 19).
- Les constantes calées sont proposées dans `docs/params_proposal.toml` ; PM les recopie dans le fichier verrouillé.
- Les stations et jours tenus à l'écart ne sont lus qu'au moment et de la façon écrits dans le protocole v3 signé, par `splits_guard`.
