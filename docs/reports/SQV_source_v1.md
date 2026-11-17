# SQV (Scalable Quality Value) — vérification source primaire, v1

Date : 2026-11-17. Source visée : Friedrich, Pestel, Schiller & Simon (2019), *Scalable GEH...*, Transportation Research Record 2673(4), 722-732. DOI 10.1177/0361198119838849.

## Verdict : [NON VÉRIFIÉ] — source primaire inaccessible

- Éditeur (journals.sagepub.com, page DOI et PDF) : HTTP 403 pour les deux. Texte intégral fermé (accès abonné).
- Métadonnées confirmées via Crossref (api.crossref.org) : titre, auteurs, revue, vol. 2673, n° 4, pp. 722-732. L'existence et la référence bibliographique sont donc vérifiées ; le contenu de l'article ne l'est pas.
- Aucun dépôt institutionnel ouvert (Stuttgart/KIT) trouvé ; PUMA Stuttgart bloqué (Anubis).

## Points demandés

| Point | Statut |
|---|---|
| (1) Formule SQV = 1/(1+sqrt((M−C)²/(f·C))) | NON VÉRIFIÉ. Aucune citation exacte, aucune page. |
| (2) f pour débits horaires | NON VÉRIFIÉ dans la source primaire. |
| (3) Seuils | NON VÉRIFIÉS dans la source primaire. |

## Source secondaire (indicatif uniquement, ne pas utiliser comme valeur)

Wikipedia « GEH statistic », lue via un outil de résumé automatique (texte « garbled » selon cet outil) :
- f = 1 000 pour un volume horaire ; 10 000 pour un volume journalier ; 1 pour trajets/personne/jour ; 10 pour distance moyenne (km).
- Seuils : SQV 0,90 très bon (≈ GEH 3,4-3,6) ; 0,85 bon (≈ GEH 5,4-5,8) ; 0,80 acceptable (≈ GEH 7,5-8,5).
- **Contradiction/doute** : l'outil a restitué la formule sans racine carrée, 1/(1+(M−C)²/(f·C)), alors que la formule présumée par la tâche en comporte une. Non tranchable sans l'article. Ne pas retenir l'une ou l'autre.
- Cohérence interne à contrôler une fois l'article obtenu : avec f = 1 000, une valeur de SQV ≈ 0,85 correspondrait à GEH ≈ 5,4-5,8 seulement pour une des deux formes ; ne pas conclure sans la source.

## Confiance
Existence de la référence : haute (Crossref). Formule, f, seuils : aucune (non vérifiés). Aucune valeur n'est à inscrire dans `data/params.toml`.

## Pour lever le doute
PM : accès EDHEC au texte (SAGE via bibliothèque) ; relever formule, définition de f (propre à l'indicateur ?), table des seuils, avec page. Ou demande d'un exemplaire aux auteurs (KIT/Univ. Stuttgart, ISV).
