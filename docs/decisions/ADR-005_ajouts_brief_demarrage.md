# ADR-005 — Ajouts au brief V1 au démarrage (P-demarrage)

Date : 2026-11-17 — Décideur : PM

## Contexte
Cadrage de démarrage de la V1 (`docs/BRIEF.md`). L'ordre V1.0→V1.9 est conservé, avec les ajouts ci-dessous.

## Décision
1. **V1.0** : présenter `docs/DEPENDENCIES.md` à PM dès qu'il est prêt ; PM valide dans la journée.
2. **V1.4b** (appli de relevé) passe en priorité juste après V1.3 ; test sur téléphone avant le 26 nov.
3. **V1.7** : mesurer aussi le pic de RAM (secteur et Paris entier) et projeter la RAM d'eqasim à 100 % Île-de-France. Pas de location de serveur avant ce chiffre.
4. **V1.8** : ajouter le SQV à côté du GEH, chiffres bruts.
5. **ADR-004** (décomposition du gain : rejeu sans adaptation, graines neuves), proposé par le tuteur, à trancher par PM. Rien n'est codé dessus avant l'ADR.
6. Compte rendu ≤ 15 lignes à chaque jalon.

## Conséquences
- Le critère « serveur loué avant le 30 nov. » dépend du chiffre RAM de V1.7 (voir STATUS).
- SQV : définition et source à fournir avant V1.8 (aucun chiffre sans source) ; question ouverte.
