# B4i : validation de la demande régénérée (v1)

28 déc. 2026, validator. Objet : ADR-010 point 11, réserves V-R2 et AUD-B4i. Pièces : `docs/reports/B4i_demande_v1.md`, `demand/provisional{,_v1}.parquet`, stats associées, diff non commité (`tests/test_demand_portes.py`, `docs/INFRA.md`). Aucun chiffre de GO / NO-GO ; runs ≤ 15 s.

```
VERDICT : SIGNÉ AVEC RÉSERVES (exécution du point 11) ; V-R2 NON levée ; AUD-B4i levable sur son objet
```

## Bloquants (avant de lever V-R2 et avant la tâche 2.8)
- **B4i-V1, doublons dans le facteur (règle figée ADR-002, ADR-009 point 5).** Sur les 732 stations du facteur, 386 appartiennent à 167 groupes K3 (`doublons_k3_v3.parquet`), soit 219 séries surnuméraires (30 %). Avec un seul membre par groupe : facteur 2,438 → 2,333 (−4,3 %), trajets 1 437 613 → 1 375 401. La demande livrée viole la règle « une série dupliquée = une seule mesure », et son effet est du même ordre que le critère de 5 % sur la somme horaire. Calculé ici.
- **B4i-V2, jumelles des tenues (V-R4).** 14 stations de calage utilisées forment 14 paires K3 avec 12 tenues notées, et 8 en forment 9 avec 8 stations hors score. Ce sont des séries **identiques** (heures égales / heures communes = 1,0 pour les 23 paires), pas « quasi identiques ». Retirer ces 22 stations : facteur 2,438 → 2,445 (+0,3 %). L'effet sur la demande est faible, mais la valeur informative de ces 12 tenues est nulle pour l'étape 7. Trancher (ADR de PM) avant de lever V-R2, puisque ce choix modifie l'ensemble d'entrée. Calculé ici.
- **B4i-V3, libellé faux dans `calib_report`.** `pipeline/pipeline/calib_report.py` l. 1712 écrit en dur « V1.6 v2 PROVISOIRE (V1.6 calée sur 869 stations…) ». C'est faux pour la demande actuelle (732 stations, 62 jours), et tout rapport 2.8 hériterait de ce chiffre erroné.

## Réserves (à documenter)
- **B4i-R1.** Les stats ne portent pas `trips_sha256` : `check_demand_artifact` prouve que les *stats* viennent du split, pas le Parquet (l'ancien Parquet avec les nouvelles stats passerait), et `demande_faits.lie_au_run` reste toujours faux. La provenance du run (comparaison de l'empreinte du fichier) atténue le risque sans le supprimer.
- **B4i-R2.** Le nouveau Parquet garde la `source` (`provisoire_mobpro_gravitaire_v1`) et l'avertissement « V1.6 » de l'ancien : seule l'empreinte permet de les distinguer. La docstring dit encore « × 2,388 ».
- **B4i-R3.** L'empreinte de l'ancienne stats (`5a6155c4…`) n'a aucune trace indépendante : ce fichier a été réécrit plusieurs fois (`64f4a81e…`, puis `fe38cdcf…` dans `V1.6_demande_v5.md`). Celle du Parquet (`35c90ace…`) est prouvée, car c'est le `SHA_BASE` commité dans HEAD et elle figure dans `V1.6_demande_v5.md`.
- **B4i-R4.** La ligne pytest du rapport producteur (297 passés, 2 échecs) n'est pas reproduite. Je mesure 299 passés et 0 échec, parce que les fichiers déjà indexés (`params_proposal_*`, `test_params_proposal_supply_signals.py`, point 7) corrigent `lost_time_per_phase_s`. Ces changements relèvent d'un autre lot : ne pas les mélanger au commit B4i.
- **B4i-R5.** Les demandes dérivées (`provisional_portes_capteurs_v1`, `provisional_v1.7*`) et `tools/m4_demande_v17.py` (qui lit `provisional.parquet` comme base V1.6) restent issues de l'ancienne base. Aucune ne peut servir en 2.8 sans être régénérée.
- **B4i-R6.** Les 10 stations de bordure entrent dans le facteur. C'est conforme à ADR-008 (visibles, jamais notées), mais à écrire dans le mémoire.

## Statut des réserves
- **V-R2 : non levée.** La condition littérale est remplie pour la base : aucune station tenue, aucun jour hors calage, ni la demande V1.6 ni son facteur relus. Mais B4i-V1 et B4i-V2 restent ouverts, les dérivés sont à régénérer, et la « demande du modèle final » (2.3) n'existe pas encore.
- **AUD-B4i : levable sur son objet.** `check_demand_artifact()` passe (vérifié). La porte 2.8 reste fermée par B4i-V3.

## Vérifié par moi
- Périmètre via `splits_guard` seul : 738 stations demandées, dont 0 tenue, 0 hors score, 10 bordure, 0 hors `calage_scope` ; 732 retenues (24 h) ; 62 jours sur 104, 0 hors calage, tous en 2025, tous mardi-jeudi. Aucune lecture directe de `splits.json` dans `demand_provisional`.
- Reproductibilité : rebuild vers `/tmp/…/scratchpad` identique octet pour octet (`f4981db6…`), 14,5 s ; les stats livrées n'ont pas été modifiées (`4dc44fff…`).
- Empreintes : `provisional_v1.parquet` = `35c90ace…` = `SHA_BASE` de HEAD ; seuls 4 fichiers modifiés après 9 h dans `demand/` et `data/processed/`.
- Chiffres recalculés depuis les Parquet : 1 407 740 / 1 437 613 trajets ; 8-9 h : 80 216 / 82 471 ; trajets touchant une porte : 1 218 732 / 1 244 590 ; facteur 2,3877 / 2,4382 ; r 0,180 / 0,205 ; 869 / 732 stations. INFRA : 29,1 s CPU = 0,008 h-cœur.
- pytest : 299 passés, 2 ignorés, 0 échec (112 s). `ruff check` vert ; `ruff format --check` : 254 fichiers conformes.

## Questions qu'un jury poserait
- Votre facteur d'échelle compte deux fois 219 séries alors que votre propre règle l'interdit : de combien vos totaux de demande sont-ils biaisés ?
- Douze stations « jamais vues » ont un jumeau exact au calage : en quoi sont-elles encore un test hors échantillon ?
- r = 0,21 entre comptages et charges affectées : un facteur unique a-t-il un sens avec une corrélation aussi faible ?
- Comment prouvez-vous que le run du GO a tourné sur cette demande, et non sur V1.6, alors que les deux fichiers portent la même étiquette ?
