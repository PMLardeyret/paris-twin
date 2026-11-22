# N1 — validation (validator, 2026-11-22)

VERDICT : SIGNÉ AVEC RÉSERVES

Bloquants : code, aucun. Rapport producteur à corriger en `N1_cycle_bloque_v2` : la phrase « L'itération 0 est identique à M3 (0 rotation de cycle, mêmes indicateurs) » est fausse pour la configuration de base (itération 0 : rotations_cycle 38 ; relative gap 7,0195 → 3,7889 ; coincés 3,031 → 3,594 % ; en route en fin 22,037 → 21,753 % ; Edie pointe 10,85 → 10,92 km/h). Vraie pour v3+v12c seulement.

## Réserves (à documenter dans le mémoire)
- R1 « Bloquée depuis 30 s » : `blocked_since[e]` est posé quand la tête a du crédit et trouve l'aval plein ; remis à None seulement si la tête sort ou si l'anneau tourne. Au rouge, `move_edge` s'arrête sur `acc < 1` avant de regarder l'aval : l'horloge continue même si l'aval s'est libéré. Le critère mesure l'immobilité depuis la première rencontre d'un aval plein, rouge compris. Négligeable à 300 s, significatif à 30 s (< un rouge de cycle 90 s). Cohérent avec 35 rotations de cycle sur 35 « au rouge » (3/3 en v3, 32/32 en base). À quantifier en N3 avant toute conclusion sur les anneaux.
- R2 Fermeture de l'anneau testée à l'instant t seulement ; sur arête à ≥ 2 voies, une tête bloquée n'empêche pas la sortie d'un véhicule en position 1. Aucun test multivoie ni avec fusions. Écrire « anneau plein persistant », pas « gridlock ».
- R3 Rouges franchis 10 fois plus tôt qu'avant (artefact admis par V1.5). Pas de compteur de véhicules ayant franchi un rouge, seulement de rotations.
- R4 Critère P1 « coincés < 1 % » mêle passages forcés à 300 s et rotations de cycle à 30 s. Base : occurrences 2 473 → 3 519, véhicules 2 130 → 2 544 (1,16 → 1,38 occurrence/véhicule). Séries avant/après N1 non comparables. **PM doit trancher si les rotations de cycle comptent dans le critère.**
- R5 30 s = constante de code sans source ; `params.json` (4231960d…) identique avant/après alors que la dynamique change (seuls `engine_version` et le binaire distinguent). Avant tout résultat du mémoire : recopie par PM dans le fichier des constantes, puis sensibilité à 15 et 60 s.
- R6 L'anneau de la base n'est pas dissous : relevés h9 25 → 24, taille max 64 → 66, rotations au rouge 11 → 37. Effet sur Bercy non démontré (objet de N3).
- R7 Temps (v3, 1 fil) : +19 / +11 / +14 % par itération (+15 % au total) : écrire « +11 à 25 % ».
- R8 1 graine, demande provisoire contaminée : aucun chiffre de trafic citable.

## Vérifié par le validator
- build release : cli.exe 5aa72341…16a4 = PERF.md ; `cargo test --release` code 0 (4 ignorés) ; clippy -D warnings code 0 ; fmt code 0 ; pytest 258 passés.
- SHA rejoués, 1 et 18 fils : v3+v12c `d05d82ad…2380a` ; base `13822da4…7ed6` (le 1 fil base n'était pas vérifié chez le producteur).
- Chiffres du rapport recalculés depuis summary.json/log.txt : conformes (coincés v3 1 492 / 1 398, base 3 519 / 2 544 ; rotations de cycle 3 et 32 ; appels de rotation 261 984 → 1 335 685 ; arrivés 68 385 / 64 894).
- (a) détection partant de la tête, cycle fermé structurellement, durée testée sur tout le cycle : pas de faux positif sur véhicule isolé ni file amont. (b) `rot_mark` exact. (c) t5b durci, t5d/n1_vehicule_isole couvrent les 300 s : tests non affaiblis. (e) constantes et splits non modifiés ; `validate()` borne dans ]0, stuck_time_s]. Aucune fuite (pas de splits, stations ou jours retenus, GEH).

## Questions d'un jury
Pourquoi 30 s, plus court qu'un rouge ? Combien de véhicules ont franchi un rouge par construction ? Un anneau plein multivoie est-il un interblocage ? « < 1 % coincés » mesure-t-il la même chose avant/après ? La conclusion tient-elle à 15 ou 60 s ?
