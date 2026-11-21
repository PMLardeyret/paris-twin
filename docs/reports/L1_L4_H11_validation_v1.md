# Validation L1 / L2 / L3 / L4 / H11 v1 — validator, 2026-11-21 (consigné par project-manager)

**Verdict : L3 REFUSÉ ; L1, L2, L4, H11 SIGNÉ AVEC RÉSERVES.**

## Bloquants
- **L3** : 12 feux sur 31 coupés ≠ « 31 intégrés ». « 19 trop proches (< 7,5 m) » faux pour 6 : feu à 15-32 m du nœud, projection ramenée en butée (s ≈ 0-5 m) : nœuds 5102, 8606, 8019, 7116, 8153, 6047 → rattachement probablement faux. 3 coupes à > 17 m de l'arête (3613, 7828, 8015). Au total 9/31 incohérents. Nœud 7179 perd son feu, l'arête 8664 le contourne.
- **L1** : la lecture « OSM jamais modifié » rend inopérante la clause « OSM+1 » (lecture inverse : 1 563 arêtes, 169 plafonnées).
- **H11** : rapport omet le défaut principal : entrées = sorties aux portes à toute heure (8 h : 34 727 / 34 709) alors que MOBPRO = 204 130 entrants / 51 103 sortants ; matrice symétrisée (M+Mᵀ)/2 (`demand_provisional.py` l. 384) avec profil horaire unique.

## Réserves
- L1 : 10 786 arêtes sans valeur OSM (pas 9 583) ; 2,9 % vient surtout d'un changement d'étiquette (8 917 `regle_1_voie` valaient déjà 1) ; BD TOPO > OSM sur 21,4 % des arêtes vs < sur 10,1 % ; 67 `trunk_link` restent au défaut.
- L2 : SHA v1 …eb81 (pas …1b81), chemin `data/processed/interim/sensor_edges_v1.parquet` ; « usable ⇒ usable_sensibilite » faux (43 violations v1, 31 v2) ; arcs 2 387/1 797 = permanents seuls ; jeu tenu à l'écart 175 → 157 stations (−10 %) à documenter.
- L3 : run de référence non physique (18,7 % en route à la fin, Edie 3,7 km/h) : aucun effet lisible ; capteur sur arête coupée lit l'amont ; seuil 7,5 m sans source.
- L4 : 26 = 7 + 19 ; clés complètes ; tL 5 s juste ; « SOURCE » pour 4 décisions PM = pas une source ; tL = 5 change les cycles Webster et tous les SHA de référence (dont 1cbbe7ae) ; `params.toml` en LF, bloc ajouté en CRLF (fin de ligne mixte) ; hash « après » non vérifié.

## Vérifié (rejoué)
cargo test 66, clippy, fmt ; pytest 242 (depuis `pipeline/`) ; ruff ; chiffres L1/L2/H11 recalculés ; SHA L3 reproduits ; aucune fuite (params, splits, field intacts).
