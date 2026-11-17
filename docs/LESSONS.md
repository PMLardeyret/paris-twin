# Enseignements de la première tentative (oct.-nov. 2026)

| Ce qui s'est passé | Conséquence | Ce que la v4 change |
|---|---|---|
| Tâches données au compte-gouttes, une décision PM à chaque étape (D1-D5, R1-R3…) | Beaucoup d'allers-retours, avancement lent (phase 1 seulement en un mois) | Brief maître unique (`docs/BRIEF.md`) et V1 autonome ; les choix techniques sont pris par les agents et consignés dans `DEC-log.md` ; PM ne tranche que la liste fermée du brief (§ 5.2) |
| Hooks inopérants sous Windows (antislashs, alias `python3` du Store, statut de `tail`) | Garde-fous silencieusement désactivés | Hooks réécrits, testés sur ~40 cas, chemins absolus, `onFailure: block`, `.gitattributes` (LF) |
| Recherche sur tout le disque (`find /`) pendant 3 h | Temps et tokens perdus | Hook `guard-bash` + règle 9 |
| `/clear` avant d'avoir noté les décisions | Décisions reconstituées de mémoire | Décisions écrites dans les ADR **avant** application ; mémoire du manager ; journal de la V1 |
| Rapport écrasé (110 vs 154 « chaine_trop_longue » non réconciliable) | Chiffre invérifiable | Rapports versionnés `_vN`, jamais écrasés |
| Changement de périmètre en cours de route (quartier → Paris entier) | Programme à revoir | ADR-001 dès le départ : Paris simulé, secteur calé, deux niveaux d'optimisation |
| Le manager appelé comme sous-agent ne peut pas déléguer | Délégation fragile | Le manager est la session principale (`"agent": "project-manager"`) |
| Couverture de tests faible au départ (58 %) | Deux bugs trouvés tard | `test-engineer` après chaque livrable, ≥ 80 % sur les modules qui alimentent un résultat |
| Données en fenêtre glissante de 13 mois côté Ville | Risque de perdre 2024-2025 | `data/raw/` conservé, sauvegardé hors PC, intégrité vérifiée (skill `data-archive`) |
| Calendrier théorique trop serré (GO/NO-GO au 30 nov.) | Dérive | Calendrier refait (`docs/PROGRAMME.md`), ordre de coupe annoncé |

## Repris du projet de Charles de Lassence (« Paris transit and traffic in 3D », nov. 2026)
- **Un brief Markdown exhaustif, puis une V1 construite d'une traite** par l'agent (1 h 39 pour sa V1), puis des itérations courtes.
- **Visualisation en site statique** : données précalculées en binaire, pas de serveur ni de clé d'API, scripts de préparation en Python avec `uv`, bâtiments Apur extrudés.
- **Ce qu'on ne reprend pas** : son trafic est une mise à l'échelle des comptages moyens, sans modèle causal ni validation. Notre valeur ajoutée est précisément le modèle calé qui répond à « que se passe-t-il si on change les feux ? ».
