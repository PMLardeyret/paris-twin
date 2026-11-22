# N2 v2 : calage conjoint portes + couche interne (demande V1.7 + N2 v2)

Étiquette : **critère ± 15 % ATTEINT en échantillon, au prix d'un résultat non physique ; NON recommandé pour N3 sans décision de PM.** Données seules, aucun run moteur. V1.7 (SHA `8f18e323…c16`) et N2 v1 (`f275b2d9…`) revérifiées intactes. Jours et stations d'apprentissage seulement (`splits_guard`, splits `3d002526…9af`, 62 jours).

## a) Méthode (tools/n2_echange_portes_v2.py ; tests/test_n2_echange_portes_v2.py ; `m4.build(k_aa, k_int, residuel_v2)`)
- Groupes de stations (apprentissage, 24 h complètes) : **près** = ≤ 1 500 m d'une porte (203) ; **loin** = toutes arêtes ≥ 3 000 m (93, définition M4). Ajustés ensemble ; les 1,5-3 km (« milieu ») ne sont pas ajustés, rapportés.
- Modèle par heure (charge statique tout-ou-rien à vide de la V1.7, forme horaire propre à chaque groupe de trajets) : débit(s,h) = Σ k_p·navettes de la porte p + k_aa·navettes internes + couche interne. La couche interne **reste le résidu de M4** (D·profil de la Ville − navettes, écrêté à 0), recalculé avec les navettes recalées ; **k_int multiplie la part libre n_int** (407 887 trajets/jour). Hypothèses N7 inchangées. Reproduction de V1.7 à k = 1 : vérifiée (écarts « avant » identiques au tableau M4).
- Paramètres : k_p (28 portes avec capteur ≤ 1,5 km), **k_rep partagé** par les 11 portes sans capteur (repli, ajusté conjointement, étiqueté `repli`), k_aa, k_int. **f_nav : k_aa = facteur sur f_nav des navettes A-A, ajusté ici** (pas nécessaire : voir g). Moindres carrés non linéaires bornés (heures 7-9 et 17-19), lignes par station + lignes « somme du groupe » fortement pondérées. Ridge des k_p vers k_rep ; λ par leave-one-door-out (LODO), règle de parcimonie fixée avant lecture : plus grand λ à ≤ 5 % du meilleur score.
- Garde-fous (**sans source**, `docs/params_proposal.toml` `[n2_v2]`) : k_p ∈ [0,01 ; 5], k_aa et k_int ∈ [0,25 ; 10]. Plancher 0,2 retiré.

## b) Critère : somme horaire simulée / observée − 1 (affectation statique de la demande générée, jours d'apprentissage)
| Groupe | V1.7 8 h | N2 v2 8 h | V1.7 18 h | N2 v2 18 h |
|---|---|---|---|---|
| Près des portes (203) | +141 % | **−2,7 %** | +60 % | **+1,2 %** |
| Éloignées (93) | −8,3 % | **+3,1 %** | −10,0 % | **−2,3 %** |
| Milieu 1,5-3 km (non ajusté) | +1 % | −14 % | −20 % | −16 % |
Les deux groupes sont à ± 15 % à 8 h et 18 h. **Circulaire** : ces heures et stations sont celles de l'ajustement. Le groupe « milieu » (non ajusté) est à la limite de ± 15 %. Tableau 24 h dans `results/N2v2/N2v2.json` (`trajets_reels`).

## c) Résultat : paramètres (λ = 10⁵, soit un facteur UNIQUE pour toutes les portes)
k_p ≈ k_rep = **0,100** (de 0,07 à 0,12) ; k_aa = **4,03** ; k_int = **1,63** ; aucune borne atteinte. Trajets 1 415 522 (V1.7 : 1 702 541) ; entrants 51 757 / sortants 51 117 par jour (516 551 / 516 559) ; couche interne 665 964. À 8 h : 7 701 entrants / 1 906 sortants. **Les trajets d'échange sont divisés par 10 et les navettes internes multipliées par 4** pour satisfaire les deux groupes.

## d) Validation croisée par porte (LODO : la porte devient repli, ses stations ≤ 1,5 km sont retirées de l'ajustement)
28 portes ; médiane des |écart| sur les stations de la porte, 8 h / 18 h : **38 % / 39 %** ; portes à ± 15 % : 5 (8 h), 4 (18 h), **3 aux deux heures**. Référence V1.7 (k = 1) : 151 % / 100 % ; 2 / 2 ; 0. Scores LODO pour λ de 0 à 10⁵ : 0,74 à 0,79 (somme des médianes) : le facteur par porte n'apporte **rien hors échantillon** au-delà d'un facteur unique. Les k_p libres (λ ≤ 10) tombent presque tous au plancher 0,01.

## e) Tableau avant / après par porte
`results/N2v2/N2v2_portes_avant_apres.parquet` (facteur, source capteur/repli, entrants/sortants avant/après, observé, écarts avant/après et LODO à 8 h et 18 h). Extrait (écart sur les stations ≤ 1,5 km de la porte ; avant → après ; LODO) :
| Porte | k | 8 h | 18 h | LODO 8 h / 18 h |
|---|---|---|---|---|
| P01 (19 st.) | 0,10 | +441 % → +58 % | +196 % → +56 % | +77 % / +64 % |
| P02 (10) | 0,10 | +179 % → +73 % | +181 % → +93 % | +81 % / +95 % |
| P07 (30) | 0,10 | +1 % → −38 % | −21 % → −35 % | −39 % / −35 % |
| P08 (28) | 0,10 | +279 % → +4 % | +119 % → +5 % | +4 % / +8 % |
| P11 (27) | 0,10 | +7 % → −43 % | −43 % → −49 % | −47 % / −50 % |
| P17 (23) | 0,10 | +56 % → −32 % | +12 % → −30 % | −35 % / −32 % |
| P31 (23) | 0,10 | +278 % → +3 % | +122 % → +4 % | +2 % / +7 % |
| 11 portes repli (P03 P04 P06 P14 P15 P18 P29 P32 P36 P37 P38) | 0,10 | non mesurables | | |
Par groupe : portes bien calées (P08, P25, P30, P31, P16…) et portes sous-estimées (P00, P05, P07, P11, P17, P20, P27, P35 : −30 à −50 %) coexistent avec un même k : le désaccord est **local au capteur**, pas piloté par la porte. Tableau complet : parquet.

## f) Fichiers
`demand/provisional_v1.7_n2v2.parquet` SHA-256 `7397d751…4954` (1 415 522 trajets), `…_n2v2_mobpro.parquet` `03f2890d…a46`, `…_n2v2_interne.parquet` `58596ae4…ec9` ; source des trajets `+n2v2_porte`. Durée ≈ 2 min 10 CPU (≈ 0,04 h-cœur), 268 tests verts, ruff propre.

## g) Pourquoi le critère n'a de valeur qu'en échantillon : cause
1. Les capteurs près des portes sont **surestimés de 60-440 %** avec les trajets MOBPRO aux portes (k = 1), ceux du loin sous-estimés de 8-10 % : un facteur qui ramène le près à ± 15 % supprime l'essentiel des trajets d'échange. Le modèle compense par l'intérieur (k_aa 4, k_int 1,6).
2. Sans k_aa (`--sans-aa`, `results/N2v2_sans_aa/`) le critère est aussi atteint (près +0,2 %/+2,8 % ; loin −2,1 %/−2,3 %) mais **k_rep tombe au plancher 0,01** et k_int = 3,1 : f_nav n'est donc pas nécessaire, la solution est seulement plus extrême.
3. Deux sommes par heure ne séparent pas portes, navettes internes et couche interne ; la LODO (38-39 %) le confirme. La cause probable n'est pas que la demande externe soit ≈ 0 mais que l'affectation tout-ou-rien à vide concentre tout sur peu d'axes près des portes (stations nombreuses, secondaires) : **mesure et modèle ne sont pas comparables** à cette échelle. Un run moteur (N3) ou l'enquête cordon DRIEAT trancherait.

## À vérifier à la main par PM
1. Accepter ou non une demande où les échanges sont ÷ 10 et les navettes internes × 4 (plausibilité MOBPRO : les entrants Paris sont connus, 516 k/jour en V1.7). Avis : ne pas lancer N3 sur ce fichier seul ; si N3 est lancé, le comparer à V1.7 + N1 sur les mêmes stations loin/milieu.
2. Garde-fous `[n2_v2]` et règle λ (sans source).
3. Groupe milieu 1,5-3 km à −14/−16 %, hors critère mais en limite.
4. Périphérique et 290 stations ambiguës non touchés ; stations/jours tenus à l'écart non lus.

## Corrections après validator (v3, 2026-11-22, rédaction seulement ; voir `N2v2_validation_v1.md`)
- R1 : le volume des échanges n'est pas identifié : au meilleur score LODO (λ = 10) les échanges sont ÷ 75 (k_rep 0,013, 20/28 portes à la borne 0,01 sans source) ; la règle retient λ = 10⁵ (k = 0,10) à score jugé équivalent : facteur 8 d'incertitude.
- R2 : le groupe 1,5-3 km, seul hors ajustement, se dégrade de +1,4 % à −14,1 % à 8 h (−19,6 % → −16,2 % à 18 h) : signal hors échantillon défavorable.
- R3 : la demande interne totale passe de 669 k à 1 313 k trajets/jour (× 1,96) ; échanges 1 033 k → 103 k.
- R5 : écarts de `--sans-aa` = modèle linéaire, pas de trajets régénérés ; tous les k à 0,01. R7 : « tout-ou-rien concentre la charge » = hypothèse non testée. R6 : constantes de travail non sourcées (W_SOMME 50, échelle 0,3, grille λ, max_nfev 300).
- Statut : artefact de diagnostic, pas une demande calée.
