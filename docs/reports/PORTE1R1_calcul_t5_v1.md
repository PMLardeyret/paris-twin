# PORTE1-R1 : tests de vérité à tL = 5 s, calcul de la charge de t5 (v1)

sim-engineer, 28 déc. 2026. ADR-010, point 7. Réserve PORTE1-R1 (`docs/RESERVES.md`). Non commité.

**Condition de PM** : la nouvelle tolérance (ou charge) de t5 doit être justifiée par le calcul, et non ajustée pour que le test passe.
**Conclusion** : aucune borne ni aucune assertion n'est modifiée. Le calcul montre que c'est la **charge** (le nombre de trajets) qu'il faut convertir, et non la borne de V/C. La bande de V/C définit la demande ; le nombre de trajets n'en est qu'une réalisation, valable pour un temps perdu donné.

## 1. Constantes (toutes lues dans `data/params.toml`, en lecture seule)

| Clé | Valeur | Source (telle qu'inscrite dans `params.toml`) |
|---|---|---|
| `signals.lost_time_per_phase_s` (tL) | 5,0 s | HCM 6e éd. ch. 19, à vérifier ; tL = l1 + (Y + AR) − e = 2 + 5 − 2 (dérivation du validator K1) |
| `signals.yellow_s` (Y) | 3,0 s | IISR 6e partie, à vérifier |
| `signals.all_red_s` (AR) | 2,0 s | IISR 6e partie, à vérifier |
| `signals.cycle_min_s` / `cycle_max_s` | 50 / 90 s | paris.fr, PC Circulation, 2020 |
| `signals.design_flow_ratio.secondary` (y) | 0,30 | choix de travail non sourcé |
| `supply.saturation_flow_vphgpl` (s) | 1 800 véh/h/voie | FHWA / Cerema, à vérifier |

Aucune constante ajoutée. Ancienne valeur de la fixture : tL = 4 s (voir le commentaire `FIXTURE : 4.0` dans `params.toml`).

## 2. Calcul

Grille de t5 : 8 × 8, voies `secondary`, 1 voie, feux Webster `reconstructed`, 2 phases, y = 0,30 par phase, Y = 0,60.

- Cycle : L = 2 tL ; C0 = (1,5 L + 5) / (1 − Y).
  - tL = 4 s : C0 = (12 + 5) / 0,4 = 42,5 s, ramené à 50 s par la borne basse.
  - tL = 5 s : C0 = (15 + 5) / 0,4 = **50,0 s**.
  - Dans les deux cas, C = 50 s.
- Vert effectif par phase (`webster_greens`, `Plan::from_greens`) : g = [C − 2(Y + AR) + 2(Y + AR − tL)] / 2 = (C − 2 tL) / 2.
  - tL = 4 s : g = 21 s.
  - tL = 5 s : g = **20 s**.
- Capacité signalisée d'une voie : s × g / C.
  - tL = 4 s : 1 800 × 0,42 = 756 véh/h.
  - tL = 5 s : 1 800 × 0,40 = **720 véh/h**.
  - Rapport : **20/21 = 0,9524**.
- V/C a priori (`vc_a_priori` : trajets de la fenêtre sur l'arête critique / capacité signalisée horaire). À charge égale, il est multiplié par **21/20 = 1,05**, si les itinéraires ne changent pas.
- **Mesure** : sur 120 paires (même graine, même règle de demi-tour, même charge, n ∈ {11 238 ; 11 800 ; 11 905 ; 12 500}), V/C(5 s) / V/C(4 s) = **1,049 à 1,051**, soit 1,05 aux arrondis d'affichage près. Les itinéraires et l'arête critique sont donc inchangés.
- **Charge équivalente** : pour garder le V/C du point déclaré, n5 = n4 × 20/21, arrondi à l'entier le plus proche (`charge_5s` dans `truth.rs`).
  - Référence : 12 500 → **11 905**.
  - Avec interdictions de demi-tour : 11 800 → **11 238**.
  - Constats imprimés (non critères) : 12 900 → 12 286 ; 14 000 → 13 333 ; 18 000 → 17 143.
- **Demande nominale** : elle est définie par le V/C a priori de l'arête critique, dans [0,7 ; 0,9) (DEC-log du 18 nov.). 9 000 trajets restent dans cette bande à 5 s. La charge n'est donc pas changée ; le test devient seulement un peu plus exigeant.

Pourquoi ne pas élargir la borne : [1,0 ; 1,09] est le domaine de surcharge modérée déclaré par PM et le validator (DEC-log du 18 nov.). Le passer à 1,15 aurait testé une surcharge plus forte que celle déclarée. Le V/C 1,107 de l'échec venait de la seule baisse de capacité de 5 %, pas d'une erreur de borne.

## 3. Chiffres avant / après (10 graines, vidange ≤ 3 h, balayage `balayage_surcharge_grille`, `PT_TL` ajouté)

| Cas | tL = 4 s (fixture avant) | tL = 5 s, charge inchangée | tL = 5 s, charge convertie (asserté) |
|---|---|---|---|
| Nominal, 9 000, 4 règles (40 runs) | V/C 0,730-0,835 ; 0 incident | V/C 0,767-0,876 ; 0 coincé, 0 rotation, tous arrivés | identique (charge non convertie) |
| Référence (demi-tours permis) | 12 500 : V/C 1,033-1,089 ; 10/10 | 12 500 : V/C 1,085-1,143 ; 9/10 (graine 8 bloquée) ; **échec V/C 1,107** | **11 905 : V/C 1,032-1,082 ; 10/10** |
| Interdits | 11 800 : V/C 1,019-1,082 ; 10/10 | 11 800 : V/C 1,069-1,136 ; 9/10 | **11 238 : V/C 1,022-1,083 ; 10/10, 0 coincé** |
| OSM boulevards | 11 800 : V/C 1,008-1,060 ; 10/10 | 11 800 : V/C 1,058-1,113 ; 10/10 | **11 238 : V/C 1,004-1,061 ; 10/10, 0 coincé** |
| OSM tous permis (octet à octet = référence) | 12 500 | — | 11 905 : identique octet à octet |

Le V/C converti reproduit celui du point déclaré à 0,007 près : 1,032-1,082 contre 1,033-1,089 ; 1,022-1,083 contre 1,019-1,082 ; 1,004-1,061 contre 1,008-1,060. L'écart restant vient de l'échantillon : à n différent, les trajets tirés diffèrent.

**Cohérence avec la prescription du 18 nov.** (« plus grand point du balayage au pas de 200 où les 10 graines vidangent, un pas sous la première rupture ») ; balayage d'information :
- Référence à 5 s : 11 905 donne 10/10 ; 12 105 donne 9/10 (graine 8, V/C 1,068) ; 12 305 donne 10/10. Le point converti est bien un pas sous la première rupture.
- Interdits à 5 s : 11 438 donne 10/10, mais V/C jusqu'à 1,107, hors du domaine déclaré ; 11 638 donne 9/10. 11 238 est le point converti dans le domaine.
- OSM boulevards à 5 s : 11 438 et 11 638 donnent 10/10 (V/C jusqu'à 1,094).
- Constat inchangé : le V/C a priori ne sépare pas les graines tenues des graines bloquées. À 5 s comme à 4 s, la rupture commence vers V/C 1,07 selon la graine.

Constats t5 à 5 s :
- au point de référence 11 905 : interdits 7/10, OSM boulevards 10/10 ;
- rupture : 12 286 donne V/C 1,07-1,13 et 10/10 ; 13 333 donne V/C 1,15-1,22 et 2/10 ;
- forte surcharge : 17 143 donne V/C 1,53, 4 856 arrivés sur 17 143.

## 4. Autres changements

- **`webster_formule_et_plan`** : L = 2 × tL est lu dans la fixture (il était codé à 8 s). C0 est calculé, puis borné. Le vert effectif de la phase 0 est vérifié sur [tL, tL + g0). Somme des verts = C − L. La formule seule reste vérifiée à L = 8 s explicite (42,5 s).
- **`charges_t5_converties_a_tl_5s`** (nouveau) : garde-fou qui vérifie tL = 5 s, C = 50 s, g = 20 s pour y = 0,30, et la conversion 12 500 → 11 905, 11 800 → 11 238. Si tL change à nouveau, ce test casse : il faudra refaire le calcul, pas réajuster une borne.
- **Fixture** `engine/core/tests/data/params_v1.json` : tL = 5,0 (patch `PORTE1R1_fixture_5s_v1.patch` appliqué, `_source` mis à jour).
- **`engine/core/tests/fixture_sync.rs`** (nouveau, issu du patch et complété) :
  - `fixture_alignee_sur_params_toml` compare la fixture à `data/params.toml` (versionné, donc aussi en CI) sur les 21 clés lues par le moteur, `design_flow_ratio` compris. Il utilise un lecteur TOML minimal sans dépendance, testé par `lecteur_toml_minimal`.
  - `fixture_alignee_sur_params_exportes` compare la fixture à `data/processed/params.json` et compare aussi les `Params` lus. Ce fichier est ignoré par git : le test est sauté en CI, avec un message.
  - Mutation (tL remis à 4,0 dans la fixture) : les deux tests échouent sur `/signals/lost_time_per_phase_s`.
- `balayage_surcharge_grille` (ignoré) : variable `PT_TL` ajoutée, diagnostic seulement.
- Une ligne au `DEC-log` du 28 déc. ; une section dans `docs/PERF.md`.

## 5. Résultats

- `cargo fmt --check` : OK.
- `cargo clippy --locked --all-targets -- -D warnings` : OK.
- `cargo test --locked` : tout vert (truth 14 ok + 1 ignoré ; fixture_sync 3 ok), 17,2 s de mur.
- t1 conservation : OK (14 400 pas, 14 000 injectés = 5 501 arrivés + 8 499 en cours).
- t2 Webster (tL = 5 s) : rapport retard(C0) / minimum = 1,000 pour Y = 0,5 ; 1,000 pour Y = 0,6 ; 1,027 pour Y = 0,7 (≤ 1,05).
- t3 diagramme fondamental : OK (occupation critique 0,1375 à 70 km/h).
- t4 déterminisme : 17 190 octets identiques.
- t5 : nominal à 0 coincé ; surcharge vidangée 10/10 aux charges converties.

## 6. Points à relire par le validator

1. Le calcul g = (C − 2 tL)/2 et le rapport 20/21 : relire `webster_greens` et `Plan::from_greens` (`engine/core/src/signals.rs`). Le rapport mesuré est de 1,049-1,051.
2. Ne pas convertir la charge nominale (9 000 trajets, V/C max 0,876 < 0,9) est un choix, justifié par la définition de la demande nominale par le V/C.
3. La conversion du point déclaré par `n × 20/21` remplace-t-elle légitimement le balayage de la prescription du 18 nov. ? Les deux concordent pour la référence. Pour les interdits, le balayage donnerait 11 438, hors du domaine de V/C.
4. La comparaison à l'export est sautée en CI ; celle à `params.toml` repose sur un lecteur minimal (nombres seulement).
5. Comme le demande ADR-010, le validator doit écrire explicitement que la charge de t5 est justifiée par le calcul.
