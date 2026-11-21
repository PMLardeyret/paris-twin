# H11 — Structure de la demande V1.6 à 8 h, v2 (ajoute le défaut principal ; `H11_demande_v1.md` conservé)

Ajout demandé après `docs/reports/L1_L4_H11_validation_v1.md`. Mêmes étiquettes que v1 : demande **CONTAMINÉE** (`demand/provisional.parquet`, SHA 35c90ace…f68c0, construite sans split), données seules, rien appliqué. Les §1-§4 de v1 restent valables (13,4 % interne / 86,6 % échange / 0 % transit à 8 h ; EGT 2018, cordon DRIEAT, DIRIF, périphérique : non trouvés). Script `tools/h11_demande.py` étendu (`asymetrie_horaire`, `par_porte_jour`), test `tests/test_h11_demande.py` (6 ok) ; commande inchangée, code 0 ; JSON `results/H11/H11_demande.json` (SHA a8e727d5…4279, local) ; T1 : `results/H11_T1/`.

## 5. Défaut principal : entrées = sorties à toute heure
Aux portes, entrées (origine = porte) et sorties (destination = porte) sont **égales à ±0,5 % à chacune des 24 heures** (rapport entrées / sorties entre 0,995 et 1,002). Exemples : 8 h **34 727 / 34 709** ; 18 h 35 271 / 35 267 ; 3 h 5 713 / 5 705 ; journée 609 372 / 609 360. Les profils horaires d'entrée et de sortie sont **identiques à 0,01 point près** (8 h : 5,70 % / 5,70 % ; 18 h : 5,79 % / 5,79 %). Il n'y a donc aucune pointe directionnelle : pas de flux entrant le matin ni sortant le soir.
**Cible MOBPRO** (RP2023 voiture, domicile-travail) : 204 130 résidents hors Paris travaillant à Paris (entrants du matin), 51 103 résidents de Paris travaillant hors Paris (sortants du matin) : rapport **3,99 : 1** (80 % / 20 %). Une demande qui garderait cette asymétrie donnerait, à la pointe du matin, de l'ordre de 4 entrants pour 1 sortant (borne haute) contre 1,00 : 1 ici.

## Causes (lues dans `pipeline/pipeline/demand_provisional.py`)
- l. 384-387 : `t_int` symétrise la matrice interne MOBPRO ; `o_arr` et `d_arr` ajoutent tous deux `(ext_in + out_)` : entrant et sortant sont **additionnés** (255 233) et attribués dans les deux sens (`tot_ext`, « porte->arr = arr->porte »). L'asymétrie 204 130 / 51 103 est perdue à la construction.
- Un seul profil horaire pour tous les trajets (`hourly_profile`, comptages 2025 de toutes les stations), sans distinction de sens ni de motif.
- Conséquence : la pointe du matin ne charge pas les entrées plus que les sorties ; la structure temporelle de l'échange est fausse même si le total horaire colle aux boucles.

## Asymétrie par porte (journée, aller et retour confondus)
Elle ne vient pas de MOBPRO (pas de dimension porte) mais des **poids** (voies ; T1 : capteurs) et des drapeaux `entree_ok` / `sortie_ok` :
- Entrées seules : P00, P03 (0 sortie). Sorties seules : P32, P34 (0 entrée). Autres portes : part d'entrées de 0,32 à 0,65, la plupart à 0,484.
- **Portes de l'Est** : entrées 119 367 / sorties 113 819 (51,2 % d'entrées). Par porte, entrées / sorties : P03 18 846 / 0 ; P04 31 409 / 6 707 (82 %) ; P14 31 404 / 33 468 (48 %) ; P32 0 / 33 495 ; P36 6 277 / 13 378 (32 %) ; P37 18 852 / 13 379 (59 %) ; P38 12 579 / 13 392 (48 %). À 8 h : 6 805 entrées, 6 480 sorties. Ces écarts relèvent de l'accessibilité des portes, pas d'un signal de trafic ; à comparer à un comptage par sens (non trouvé).

## 6. Correction proposée (NON appliquée)
1. **Garder l'asymétrie MOBPRO** : deux blocs dirigés au lieu de `ext_in + out_` dans les deux sens. Aller du matin : porte vers arrondissement de travail pour `ext_in` (204 130), arrondissement de résidence vers porte pour `out_` (51 103) ; retour du soir : sens inverse. Source : MOBPRO RP2023 (déjà au dépôt), pondération IPONDI.
2. **Profils d'entrée et de sortie distincts** (aller : pointe du matin ; retour : pointe du soir). Source possible : débits par sens des stations d'accès, jours de calage via `splits_guard` ; à défaut, heures de départ domicile-travail EGT 2018 / EMP 2019 (non trouvées, Omnil 403). Total horaire toujours cadré par les boucles (structure OD non touchée).
3. **Par porte** : garder les poids actuels en attendant un comptage par sens ; rien d'inventé pour les portes de l'Est sans DIRIF.
Non chiffré : l'effet sur les pointes (aucun run).
