# Script de splits v4 : limites (2026-11-20, v3 intacte)

Aucun changement de code ni du JSON de splits (SHA-256 inchangé `61b3de5b94b409d1e503123d808b70c87cb718c5af0c98159cf7c8210f2f7b45`). Cette note ajoute les limites relevées par le validator (`docs/reports/V1.6-ctrl_validation_v3.md`).

## Limites
1. **Arêtes consécutives non couvertes** : 9 paires de stations sur des arêtes consécutives (le nœud aval de l'une est le nœud amont de l'autre) ne sont pas dans les liens (même arête, sens opposés, milieux à 200 m). 4 de ces paires sont dans des groupes différents. Au plus 8 stations sur 876 sont concernées (chiffres du validator, non recalculés ici). Effet : une station tenue à l'écart peut avoir une voisine immédiate de calage ; le GEH « hors échantillon » est alors légèrement optimiste pour ces stations.
2. **`JOURS_EXCLUS` codé en dur** dans `tools/make_splits.py` (2025-05-15 : aucune donnée `usable`, décision PM F3). Le script ne détecte pas ces jours seul ; un autre jour sans donnée ne serait que signalé (« jours retenus sans aucune donnée `usable` »), pas exclu.
3. **Équilibre des plis** : débit moyen par pli de 326 à 422 veh/h (+29 % entre le plus faible et le plus fort), car les groupes de 41 à 60 stations ne se répartissent pas finement. Les quartiles servent à l'équilibrage seulement.
4. **Strate Q4 (débits forts)** : de 18 à 27 stations selon le pli.
5. **Couverture des jours** : aucun jour de validation en février ni en septembre (septembre : 8 jours de calage, 5 de réserve ; février : 5 de calage, 1 de réserve). Les saisons correspondantes ne sont donc pas validées hors échantillon.
6. Le choix du ou des plis tenus à l'écart reste à PM ; tant que `plis_tenus_a_l_ecart` est « choix PM », le garde-fou refuse de s'appliquer (TypeError).
- Limite 1a : la distance de séparation à 200 m est calculée entre milieux d'arêtes (métrique des milieux), ni distance géométrique entre capteurs ni distance sur le réseau routier.
