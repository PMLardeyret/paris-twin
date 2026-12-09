*Recopié par le project-manager à l'identique du compte rendu du validator (procédure ratifiée dans DEC-log le 26 nov.).*

# Porte 1 : validation (v1), 9 déc. 2026

validator. Ce rapport ne remplace aucune version précédente. Je n'ai lancé aucune simulation longue. Je n'ai touché ni `data/params.toml`, ni `data/splits.json`, ni `.claude/`. Sauf mention contraire, tous les chiffres sont calculés ici.

```
VERDICT : SIGNÉ AVEC RÉSERVES
Bloquants (à corriger avant d'aller plus loin) :
- Aucun.

Réserves (à documenter dans le mémoire) :
- PORTE1-R1. Les tests de vérité (truth.rs) lisent la fixture engine/core/tests/data/params_v1.json, pas data/params.toml. Écart connu : lost_time_per_phase_s vaut 4,0 s dans la fixture et 5,0 s dans params.toml (l. 248). Le test Webster (t2) et la capacité s·g/C sont donc prouvés avec un temps perdu que le modèle de calage n'utilise pas. Aucun test ne vérifie ces propriétés avec les valeurs verrouillées. Non bloquante pour la Porte 1. Porte : avant la tâche 2.1 (feux Webster du secteur).
- PORTE1-R2. La bande d'occupation critique (12-15 %) n'est vérifiée qu'à 70 km/h (choix consigné dans DEC-log le 18 nov.). D'après le modèle, s × l_eff / v donne 0,141 à 70 km/h, 0,198 à 50 km/h et 0,330 à 30 km/h (calculé ici avec s = 1 800 véh/h/voie et l_eff = 5,5 m). Les voies de Paris sont à 30-50 km/h : l'occupation critique du modèle y sort de la plage plausible de 10-18 %. Or les seuils d'état de trafic (fluide < 15 %) et le critère « état de trafic ≥ 2/3 » reposent sur cette occupation. Cette réserve n'est pas inscrite dans RESERVES.md. Non bloquante. Porte : avant le calage du secteur (tâche 2.5).
- PORTE1-R3. ADR-003, § Conséquences (« Feux du secteur, option B … plus un relevé d'une journée »), et ADR-007, annexe l. 45, décrivent encore l'option B. Ils contredisent l'amendement d'ADR-007 (option A), signé le 09/12/2026. C'est de la rédaction, dans des fichiers de PM. Non bloquante.
- PORTE1-R4. Trois réserves non bloquantes avaient pour porte « P1 » et restent ouvertes :
  - R-010 : « 1 arête chacune » figure encore dans O5_stations_magenta_v2.md ;
  - R-035 : « minimum 609 h » et 1 945 / 1 398 contre 1 934 / 1 387 ne sont pas réconciliés ;
  - R-022 peut être levée : `ruff format --check` donne le code 0 sur 248 fichiers, vérifié le 9 déc.
  R-010 et R-035 sont à lever ou à reporter sur une porte explicite.
- PORTE1-R5. ADR003_fiche_secteur_v3.md, l. 59, dit encore « 1 station × 41 jours × 5 h = 205 heures-capteurs ». ADR-008, corrigé, retient 1 × 21 × 5 = 105. Il n'existe pas de v4 de la fiche (reste de P1-N3). À corriger avant la signature de la fiche (tâche 2.5).
- PORTE1-R6. L'absence de blocage (t5) et la conservation (t1) sont prouvées sur une grille synthétique 8 × 8. Les tests sur le réseau de Paris (paris.rs) sont ignorés : il leur faut les données. Les anneaux observés sur Paris restent ouverts (R-013 et R-025). Pas de lien avec la Porte 1, mais « pas de gridlock » ne vaut pas encore pour le réseau réel.
- PORTE1-R7. Dans t1, les trajets non routables ne sont jamais injectés. Le test vérifie departed + unroutable = 14 000, mais sans borner unroutable. Un taux élevé de trajets non routables passerait sans être vu. Mineur.

Vérifié par moi (commandes relancées, chiffres recalculés) :
- Moteur (engine/), le 9 déc. 2026 :
  - `cargo test` : code de sortie 0. Résultats par binaire de test : cli 10, twin_core 13, assign 10, h10_phases 2, h1_min_storage 3, h8_uturns 8, paris 0 (3 ignorés), sector 6, t2_criteria 7, truth 13 (1 ignoré : balayage_surcharge_grille, diagnostic). Total : 72 réussis, 0 échec, 4 ignorés. C'est le chiffre du commit fbd41d5.
  - `cargo clippy -- -D warnings` : code 0. `cargo clippy --all-targets -- -D warnings` : code 0, aucun avertissement. `cargo fmt --check` : code 0.
  - Aucun `.unwrap()` ni `.expect(` dans core/src et cli/src avant la ligne `#[cfg(test)]` de chaque fichier.
- Pipeline : `uv run pytest -c pyproject.toml ../tests` (depuis pipeline/) donne le code 0, 292 réussis, 11 avertissements de dépréciation (polars `is_in`, shapely `ops.transform`). C'est le chiffre de STATUS.
- Ruff 0.17.3 : `ruff check ..` donne le code 0 (« All checks passed ») ; `ruff format --check ..` donne le code 0 (248 fichiers déjà au format).
- Tests de vérité (truth.rs, lus et relancés) :
  - t1, conservation : departed = arrived + en cours, vérifié à chaque pas, en surcharge, avec les invariants de stockage (dépassement ≤ 1 véhicule) ;
  - t2, Webster : retard à C0 ≤ 1,05 × le minimum simulé, pour Y = 0,5 / 0,6 / 0,7, sur 30 graines ;
  - t3, diagramme fondamental : branche montante, plafond à 3 % de s, occupation critique à 10 % de la valeur analytique, branche descendante ; vitesses 70 / 50 / 30 km/h ;
  - t4, déterminisme : Parquet identique au bit près pour une même graine, parallèle = séquentiel, une autre demande donne une autre sortie ;
  - t5 : pas de blocage à V/C 0,7-0,9 ;
  - les 13 sont verts. truth.rs et la fixture n'ont pas changé depuis fbd41d5 (24 nov.).
- ADR-003 : « SIGNÉ par PM le 24 nov. 2026 », bloc de signature « PM : PM Date : 24/11/2026 ». Secteur : Magenta / faubourg Saint-Martin, 44 stations avec débit et 75 carrefours à feux, critère ≥ 30 / ≥ 20.
- ADR-007 : amendement « option feux : A (décision du 26/11/2026) », signé « PM : PM Date : 09/12/2026 ». La tâche 1.f a disparu de PROGRAMME.md.
- Splits : `splits_guard.splits_hash()` donne 0f93cc6a2cddf444037484b755c05cc31e393601b14d2f37ebb648625d0cc8b4, identique à ADR008_splits_v3.md l. 17. data/splits.json est versionné et n'a aucune modification en cours (`git status`). Le hachage direct par `sha256sum` est bloqué par guard-bash ; je suis passé par splits_guard, la voie prévue par DEC-log le 26 nov.
- Chiffres recalculés à partir de splits_guard :
  - 62 jours de calage (rapport : 62) ;
  - 738 stations visibles (rapport : 738) ;
  - stations notées : calage 728, tenues 126, bordure 10, hors score 12 (rapports ADR008_splits_v3 et P1-N4 : identiques).
- Recalculés à la main :
  - 37 × 21 × 5 = 3 885 h-capteurs (fiche v3 : 3 885) ;
  - 1 × 21 × 5 = 105 (ADR-008 corrigé : 105) ;
  - 3 918 / 75 565 = 5,18 % (R-009 : 5,2 %).
- Réserves : R-002 levée, confirmé. N3_runs_depart5h_v2.md n'a qu'un commit (64e04f1) et aucune modification en cours. P1-N0 reste ouverte : N3 v4, l. 7 (« non vérifiée dans les journaux Windows ») et l. 10 (« mise en veille probable »), contredit son en-tête (« la veille est établie ») ; il n'y a pas de v5. C'est de la rédaction, non bloquante, à corriger avant toute citation de N3.
- R-003, R-004 et R-026 ne concernent pas la Porte 1 :
  - R-003 porte sur deux bases de demande mélangées dans le rapport P3_echanges_div10 ; sa porte est « avant toute citation de P3 », où P3 désigne ce rapport et non la Porte 3 ;
  - R-004 vise L3, parqué (Porte 3, si L3 est repris) ;
  - R-026 vise l'indicateur de convergence (Porte 3).
  Aucune ne touche les critères de la Porte 1 (secteur signé, tests de vérité, /gate). R-001 est gelée : non bloquante pour la Porte 1, par décision de PM du 24 nov.
- Fuites : non auditées en entier ici, car la Porte 1 ne produit aucun résultat. Aucun run depuis les splits v3. `score_stations("tenues")` n'est toujours pas branché (P1-N5).

Questions qu'un jury poserait sur ce résultat :
- Vos tests de vérité tournent avec un temps perdu de 4 s, votre modèle avec 5 s : qu'est-ce qui prouve que Webster est retrouvé avec les paramètres réellement utilisés ?
- À 50 km/h, votre modèle place l'occupation critique à 20 % ; vos seuils d'état de trafic mettent « fluide » sous 15 %. Le critère « état de trafic bien classé ≥ 2/3 » n'est-il pas biaisé par construction ?
- Vous montrez l'absence de blocage sur une grille 8 × 8, mais vous avez observé des anneaux sur Paris. Pourquoi les tests de vérité ne portent-ils pas sur le réseau réel ?
- Pourquoi une tolérance de 5 % autour du minimum de Webster, et de 3 % sur le plafond de débit ? Ces seuils ont-ils été fixés avant d'écrire les tests ?
- La validation spatiale du secteur repose sur une seule station tenue à l'écart : en quoi est-ce une validation ?
- La Porte 1 passe le 9 déc. au lieu du 29 nov., et le GO / NO-GO tombe le 22 déc., alors que les tâches 2.1 et 2.2 ne sont pas lancées : quel est le plan si l'écart de 10 % ou le seuil de 55 % de GEH ne sont pas atteints ?
```
