# ADR-002 — Traitement des capteurs (décisions D1-D5, R1-R3, 1.4)

- **Statut** : accepté par PM (oct. 2026)

| Réf. | Décision |
|---|---|
| D1 | `etat_barre` code 3 conservé avec `flag_barre3` ; code 2 exclu ; question posée à la DVD |
| D2 | Un représentant par groupe de séries copiées : 1 406 stations indépendantes en 2025 |
| D3 | Journée complète ≥ 20 h (sensibilité 18/22 h) ; bornes d'état 15/30/50 % issues de la notice Ville (à citer) |
| D4 | Coordonnées imputées par préfixe avec `coord_imputee` ; 28 sites exclus |
| R1 | Représentant choisi après appariement, apparié d'abord (102 groupes récupérés, 563 restent non appariés : limite à documenter) |
| R2 | Une série dupliquée = une seule mesure sur l'arc du représentant ; autres arcs `observe=false` ; jamais de somme par arc OSM (843 arcs observés) |
| R3 | Hausdorff 20 m maintenu ; révision après vérification PM (PROGRAMME 1.a) (> 2/10 faux → 15 m ; > 50 % des ambigus justes → 25 m) |
| 1.4 | Fenêtre de 1,5 km ; fenêtres chevauchantes regroupées en zones ; axes préfectoraux exclus (liste extraite de l'arrêté du préfet de police, source validée par PM) |
| Données | Compositions du trafic : usage recherche, Ville citée, pas de données après 2022 (limite) |
