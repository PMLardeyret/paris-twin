# S2 (tâche 2.2) : validation v2

28 déc. 2026, validator. Objet : `S2_bordure_v2.md`, règle au DEC-log (4cf6cc3). Je n'ai relu que B1, B2 et ce que la correction peut casser.

VERDICT : SIGNÉ AVEC RÉSERVES (0 bloquant).

## B1 et B2 : levés
- B1. La cible vaut min(M, Q), avec Q tiré de `cap_vps` (params.toml). k ne sert plus qu'en sensibilité, via `--border-k`, étiquetée dans la provenance. Recalculé ici : 84 entrée-heures, 0 bornée, Σ cible = Σ M = 24 525,9. La sensibilité k donne 31 bornées et une cible de 18 269,8 (−25,5 %). Tout est identique au rapport.
- B2. La série n'est posée que sur les arcs du représentant : Voltaire 9337 passe en a priori, il reste 6 entrées observées. M est identique à la v1 sur les 144 lignes communes (24 525,9 = 27 870,4 − 3 344,5).

## Réserves (une ligne chacune)
- V2-R1. La règle B1 a été prise par le manager, au DEC-log (« PM peut inverser »), alors que l'audit 2.2 demandait un ADR. PM doit la ratifier.
- V2-R2. Les lignes v1 du DEC-log (k, arc d'un doublon) sont remplacées par la nouvelle règle, mais ni barrées ni marquées comme telles.
- V2-R3. R7 s'aggrave : 12 073 des 24 302 injections réutilisent un tronçon (50 %), et 87 % sur Oberkampf (M/P jusqu'à 10,7). Les mouvements tournants en aval viennent de très peu d'itinéraires a priori.
- V2-R4. La borne de capacité n'est jamais atteinte (0 sur 84). Le feu aval reste le seul limiteur.
- V2-R5. La station de calage 1309, en aval de Voltaire, est maintenant alimentée par l'a priori (s'ajoute à R6 de la v1).

## Vérifié par moi
- cargo test : 85 passés, 4 ignorés. Clippy et fmt sont verts.
- pytest : 312 passés, 2 ignorés. Ruff est vert.
- Les 6 empreintes sont identiques.
- Essai à 2 graines : 75 397 trajets arrivés, 0 coincé. Parquet `ebf6a1e4…` identique entre 1 et 20 fils.
- V-R2 (`--bordure --run-provenance`) : CONFORME. 6 stations, 62 jours, 39 722 692 lignes brouillées.
