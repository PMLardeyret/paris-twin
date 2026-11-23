# N3 run A : validation (validator, 2026-11-23)

VERDICT : SIGNÉ AVEC RÉSERVES (0 bloquant ; diagnostic 1 graine, rien pour le mémoire). Run B non terminé.

- R1 B : veille moderne Kernel-Power 506/507 du 22/11 18:13:03 au 23/11 09:45:27 ; B n'a eu que ~2,3 h de machine éveillée. « Non terminé en 4 h » trompeur. A a pourtant calculé pendant une veille antérieure (15:28-17:27) : veille et suspension non équivalentes.
- R2 « Entrant » : sens défini par l'aval de l'arête la plus proche de Notre-Dame (centre approché), pas par la porte la plus proche. 203 stations proches : 173 multi-arêtes, 16 sens mixtes, 10 changent selon la porte (~8 % ambigus). Ratios 0,92 / 0,61 sur classement ambigu.
- R3 Anneau « déplacé » non étayé : 16 arêtes restantes dans un anneau de 134 ; 1 207 arêtes distinctes en anneau (M5 g1 : 502) ; 149/671 relevés sans arête du premier anneau. Lecture juste : propagé, non dissous.
- R4 « 40 à 190 arêtes » = relevés rings.csv, pas cycles tournés ; attribution causale à N1 sur 1 graine.
- R5 Pas de dispersion : M5 3 graines coincés 30-34 k, relevés 758-763, en route 20 h 946-962 k ; A hors plage partout (54,7 k ; 671 ; 936,8 k). « presque identiques » à requalifier.
- R6 O1 mal posée face au code (rotations déjà dans les coincés, sim.rs l. 959-961, borne ≥ 2 672) ; < 1 % échoue de toute façon (coincés seuls 4,50 %). À redéfinir par PM.
- R7 « Entrants 8 h » : départs demande vs débit arêtes d'origine (transit inclus, attente exclue) : non homogènes.
- R8 « Coût de N1 » confondu avec 2 runs simultanés et la veille ; 30 s = défaut codé (params.rs l. 100-102), absent de params.toml ; déterminisme de A non vérifié.

Vérifié : SHA (cli.exe 5aa72341…, Parquet A 9a65d28b…, demandes, params.json 4231960d…, params.toml 1961aeb8…, splits 3d002526…) ; cargo test --release 63 verts ; Edie 8,4958 / 8,7783 ; GEH 17,59 % (8 h), 0 % (18 h) ; conservation 280 058 + 936 822 = 1 216 880 ; anneaux 671 / 191 / 16/42 ; M5 g1 reproduit ; aucune fuite (splits_guard, 62 jours, 701 stations).
Jury : sens entrant sans les 16 ambiguës ? Effet N1 vs bruit entre graines ? N1 déplace-t-il le blocage ? B : modèle ou machine ?
