# S5 : validation de l'audit de l'offre, des couches, de l'affectation statique, de la proposition en deux tests et de 1559 (v1)

*Recopié (condensé, chiffres inchangés) par le project-manager depuis le compte rendu du validator.*

28 déc. 2026, validator. Commit `1f8e67a`. Aucun chiffre GO calculé.

VERDICT : **REFUSÉ pour le rejeu GO v2 en l'état.** Les calculs de l'audit, des couches et de l'affectation sont reproduits et signés comme calculs. Sont refusés : la conclusion « pas un problème d'itinéraires », la proposition en deux tests telle quelle, et tout rejeu à protocole non gelé.

## Bloquants
- **B1. Itinéraires : conclusion non établie.** Le coût BPR est inerte (t/t0 ≤ 1,030 dans le secteur, p99 Paris 1,034), la capacité est 3 à 9 fois trop haute (audit) et la demande à 0,54. À écrire comme constat conditionnel ; ne pas écarter la cause (c).
- **B2. Protocole non gelé** : plan v1 ou v3 ; variante de couches (`2rm_hors` : +22 % de trajets) ; itinéraires à vide ou à l'équilibre ; agrégation des états.
- **B3. α = 0,15 et β = 4 non signés** : interdits dans un chiffre GO. `params_proposal.toml` dit la sensibilité α = 1 faite ; le rapport dit qu'elle a été arrêtée.
- **B4. Proposition en deux tests non signable** : ±15 % TAG appliqué hors bande (sous 700 véh/h : ±100 véh/h) ; sélection de 12 série-heures sur 140 biaisée ; densité critique de Natterer (réseau) transposée à l'arc ; occupation simulée moyennée sur l'arête, pas à la boucle.

## Réserves
- R1. Le s apparent (200-621) n'est pas une capacité : 1548 est non fluide 29 % des heures de nuit à ~500 véh/h (boucle dans la file) ; voies BD TOPO contre OSM le font varier du simple au double (1558).
- R2. Un modèle « toujours fluide » obtient 76,2 % sur le critère des états (seuil 2/3).
- R3. Le moteur ne lit pas la classe : les couches ne changent que la répartition ; en `2rm_hors`, 313 054 deux-roues compteraient comme des voitures.
- R4. Rivoli entre dans les sites retenus pour les arrondissements 9, 10, 18 ; aucun site dans le 10e.
- R5. BPR mal adapté à un réseau à feux ; 99 arêtes de Paris à v/c > 1 (jusqu'à 3,77).
- R6. Provenance du binaire de l'audit différente du binaire actuel ; CSV identique.
- R7. Rédaction : « rien n'est commité » faux (S5_affectation) ; « 29 séries » dans PROGRAMME.
- R8. 1559 : sens opposé démontré ; série de qualité douteuse.

## Vérifié par le validator
cargo test 99/0 ; pytest 412 passés, 2 ignorés ; ruff vert. Audit reproduit (JSON `b08a5e6821034b2e`) ; états 76,2 / 13,1 / 6,5 / 4,1 % ; v/c 0,086, corrigé 0,094, observé 0,17. Affectation : injections a priori 34 617 → 34 461 (−0,45 %). Couches : total central / base = 0,9996 ; pas de double compte avec le facteur ; V-R2 lu CONFORME (non relancé). Aucune fuite.
