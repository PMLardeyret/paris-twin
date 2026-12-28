# S5 couches de véhicules (tâche 2.4, ADR-010 p.22a)

28 déc. 2026, data-engineer. Source de la composition : **Ville de Paris**, « Compositions du trafic à Paris » (`data/raw/compositions`, sha256 59b0250f…, licence non précisée ; usage de recherche, ADR-002). **Limite : moyennes du 15 au 17 novembre 2022, rien après**, appliquées à l'année de calage 2025.

## 1. Méthode, fixée avant tout calcul

- **Catégories** : VP -> `car` ; utilitaires -> `van` ; poids lourds -> `hgv` ; taxis -> `taxi` ; deux-roues motorisés -> `motorcycle` ; bus + cars -> `bus`. Vélos, Vélib', trottinettes : exclus.
- **Pas de double compte** : la demande actuelle est déjà mise à l'échelle sur `q`, donc représente le total compté. Pour chaque paire de zones (i, j), les couches s'ajoutent au gabarit gravitaire T : `T_c[i,j] = T[i,j] × (r_c(i) + r_c(j)) / 2`, avec `r_c = véhicules c / VP` ; puis **un seul** facteur d'échelle, recalculé sur la somme VP + couches. Les couches ne s'ajoutent pas au total compté, elles le partagent.
- **Pas d'annulation** : un ratio identique partout s'annulerait exactement avec le facteur d'échelle (simple étiquetage). Seul un ratio variable dans l'espace agit. Chaque zone (20 arrondissements, 39 portes) reçoit donc la composition de ses sites les plus proches ; la règle est la même partout, sans traitement propre au secteur.
- **Règle des sites** : les **4** sites les plus proches (nombre repris de S3, sans coupure de distance), distance en Lambert-93 entre le site et le centre de la zone (centroïde du polygone ; moyenne des nœuds pour une porte). Effectifs sommés sur les deux sens et les 14 heures (7 h-21 h). Périphérique exclu (4 sites). Boulevard Ney exclu : la source lui donne les coordonnées de la place de Clichy (S3 R2). Restent 13 sites.
- **Heures** : un ratio unique par zone, appliqué aux 24 heures ; le profil horaire du total reste celui des boucles. La nuit est une extrapolation.
- **Deux-roues** : on ne sait pas si les boucles les détectent. Central : ils sont comptés (dans le total calé, comme en S3). Variante `2rm_hors` : le facteur d'échelle est calé sans eux, puis ils s'ajoutent au même facteur.
- **Sensibilités publiées, non retenues** : `sans_rivoli` (rue fermée aux VP : le site sort du vivier) ; `2rm_hors`.
- **Structure** : les couches reprennent l'OD domicile-travail du gravitaire (et le profil des boucles). C'est une hypothèse, fausse surtout pour les bus (lignes : GTFS à faire), les taxis et les poids lourds. Aucun transit ajouté.
- Aucun réglage sur une métrique du GO, aucun test GO.

## 2. Résultat

Fichier : `demand/provisional_couches_v1.parquet` (sha256 `0d6be089…`), stats `data/processed/demand_provisional_couches_v1_stats.json` (composition et sites de chaque zone). Graine 20261118. `provisional.parquet` n'est pas écrasé et se reconstruit à l'identique avec le code modifié (`e07fafc7…`).

| Demande | Trajets/jour | car | van | hgv | taxi | motorcycle | bus | Facteur d'échelle |
|---|---|---|---|---|---|---|---|---|
| base (tout `car`) | 1 381 340 | 1 381 340 | 0 | 0 | 0 | 0 | 0 | 2,343 |
| **central** | **1 380 772** | 724 417 (52 %) | 219 181 (16 %) | 40 146 (3 %) | 99 229 (7 %) | 255 583 (19 %) | 42 216 (3 %) | 1,229 |
| `sans_rivoli` | 1 383 314 | 739 975 | 219 366 | 39 926 | 88 138 | 257 167 | 38 742 | 1,255 |
| `2rm_hors` | 1 691 339 | 887 313 | 268 464 | 49 102 | 121 727 | 313 054 | 51 679 | 1,505 |

- Le total central égale celui de la base à 0,04 % près : les couches partagent le total compté. Le facteur d'échelle, lui, porte désormais sur le gabarit VP.
- **Effet spatial** (ratio non-VP/VP ; moyenne Paris 0,91) : arrondissements 9, 10, 18 et porte P02 = 1,15 (sites : Clichy, porte de la Chapelle, Beaubourg, Rivoli) ; 19e = 1,08 ; minimum 0,75. Un trajet interne au 10e pèse donc environ 13 % de plus, relativement à la moyenne, qu'en base (9 % avec `sans_rivoli`, ratio 1,04 contre 0,87). Effet sur les flux du secteur : **non mesuré** (aucun test GO) ; les trajets qui partent du secteur vers ailleurs en reçoivent moins (moyenne des deux extrémités).

## 3. Contrôles

- V-R2 (`tools/verif_demande_tenues.py --couches`, sortie `data/processed/verif_demande_tenues_s5_couches_v1.json`) : **CONFORME**, 496 stations et 62 jours de calage ; 39 118 871 lignes de comptages brouillées sans effet ; témoin sensible.
- Déterminisme : 4 constructions identiques (livrée, vérificateur, deux relances).
- pytest 412 passés, 2 ignorés ; ruff propre.

## 4. Limites et suite

- Composition de 2022 (Ville de Paris), 3 jours de novembre, 7 h-21 h, 13 sites, aucun dans le 10e.
- **Le moteur ne semble pas lire `classe`** (aucune occurrence trouvée dans `engine/`) : un deux-roues ou un poids lourd y pèserait comme une voiture. Sans équivalence par classe, les couches n'agissent que par la répartition spatiale (sim-engineer ; valeurs d'équivalence à sourcer).
- Les flux de bordure et les runs existants reposent sur la demande de base : à reconstruire avec celle-ci avant le GO v2 si elle est retenue.
- Bus : OD gravitaire et non GTFS ; transit absent.
- Pour PM : retenir Rivoli dans le vivier (central, fixé avant calcul) reste discutable.
