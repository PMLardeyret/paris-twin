# État du projet — 2026-11-24
Jalon courant : phase 1, vers la Porte 1 (dim. 29 nov.) — ADR-007 appliqué ; ADR-003 signé ; ADR-008 (validation du secteur) rédigé, splits non signables sans décision de PM.
Prochaine échéance : dim. 29 nov. — Porte 1 (secteur signé, tests de vérité verts, `/gate`, appli de relevé testée) ; GO / NO-GO mar. 22 déc. 2026.

## Fait depuis le dernier point
- ADR-007 signé par PM (option feux B) et appliqué : CLAUDE.md (règles 17-19, règle 16 complétée, dates, périmètre feux), PROGRAMME.md (phases 1-2 réécrites), ADR-001 (ligne « amendé »), ADR-003 corrigé (critère 30 stations avec débit / 20 carrefours ; feux B ; plan B secteur + couronne 1 km).
- `docs/RESERVES.md` (43 réserves ouvertes, 5 bloquantes) et `docs/EXPERIENCES.md` (21 fiches rétroactives) créés.
- Chiffres du run B v4 et du lot P : validator, `P_chiffres_validation_v1.md` — AVEC RÉSERVES ; P3 REFUSÉ ; B v3 et v4 morts sans trace (machine éveillée). Code engine : cargo test 72 verts, clippy et fmt sans alerte.
- Fiche secteur `docs/reports/ADR003_fiche_secteur_v1.md` (non revalidée) : 44 stations usable, 34 séries après K3, 9 de calage, 75 carrefours, 16 carrefours proposés pour le relevé.
- Travail local commité et poussé (voir git log).

## En cours (agent, tâche, attendu le)
- Rien ne tourne. Aucun run lancé (ADR-007).

## Bloqué
- Run B / conclusion sur N2 v2 : B v3 et v4 morts (R-001) ; en pause (ADR-007).
- P3 : chiffres à refaire sur la bonne base de demande (R-003), en pause.

## À faire par PM (100 % humain)
- [ ] Courriers à la Ville : envoyés ? Date dans `CONTACTS.md` (sinon les envoyer) — mar. 24
- [ ] Veille désactivée sur secteur pendant les runs ; `/usage` — mar. 24
- [ ] Répondre aux deux décisions ci-dessous, puis signer ADR-008 et recopier `data/splits_proposal_adr008.json` sur `data/splits.json` — ven. 27
- [ ] Relevé : prévoir les comptages manuels de 15 min (Fbg Saint-Martin, Bonne-Nouvelle, Villette, Temple)
- [ ] Fiche V1.3 : 10 appariements tirés au hasard — jeu. 26
- [ ] AI_LOG : colonne PM ; déposer les trois rapports du tuteur du 18 nov. dans `docs/reports/` — ven. 27
- [ ] Tester l'appli de relevé V1.4b (option B, tâche 1.f) — avant le 29 nov. ; une journée de relevé sur 16 carrefours avant le 11 déc.
- [ ] Page pour le directeur (mode de travail avec l'IA, feux, accès EGT) — lun. 30
- [ ] DVD : réponse ? sinon CADA ; sauvegarde de `data/raw/` hors du PC

## Décisions attendues de PM
1. **Hook bloquant le validator** : il a calculé le SHA de `splits_proposal_adr008.json` et de `splits.json` ; `guard-bash` a répondu « écriture dans un fichier verrouillé » (faux positif probable). Rien rejoué à sa place. Soit tu lances toi-même, depuis `pipeline/` : `uv run python ../tools/make_splits_adr008.py --out <tmp>` deux fois (SHA identiques ? attendu c8530350…1231) puis `uv run python ../tools/verif_splits_adr008.py --runs-passes` (6 échecs attendus) ; soit tu lèves le faux positif.
2. **Étiquette des 3 tenues (R-047)** : 2 étaient du calage dans le fichier signé (correction de demande non prouvée sans elles) ; l'une a une jumelle K3 visible, l'autre est à 49 m d'une visible. Maintenir l'étiquette « aucune par le calage final », ou ne tenir que la station propre (205 heures-capteurs) ?

## Risques actifs
- Règle A : 2 tenues sur 3 déjà vues (N2 v2, N3) ; validation spatiale très faible.
- Seulement 9 stations de calage dans le secteur : validation hors échantillon fragile.
- Runs longs perdus sur le portable (3 runs + B v3/v4) : veille et morts sans trace.
- Plans de feux : référence synthétique tant que la Ville ne répond pas (courriers : état à confirmer).
- 5 réserves bloquantes ouvertes (`RESERVES.md`) : `/gate` refusera la Porte 1 tant qu'elles ne sont pas levées ou requalifiées.
