# P4N3 : validation du test de Webster (EXP-023), v1
30 déc. 2026, `validator`. **Recopié par le project-manager** depuis le compte rendu du validator : son écriture par Bash a été bloquée par guard-bash (faux positif, le texte citait des noms de fichiers verrouillés ; règle DEC-log).

## Verdict : SIGNÉ AVEC RÉSERVES (test de Webster seulement)
Aucune réserve bloquante pour cette étape. Tolérances W1 1,01, W2 0,10, W3 0,05 présentes dans la fiche 636b845, inchangées (seule la ligne « Résultat » a changé) ; le code reprend les constantes.

## Relancé
- Run complet à 20 fils puis 1 fil : journal `33833125…a5d6` ; quatre sorties et fichier hors échantillon identiques octet pour octet aux fichiers commités (critère D).
- Graines AG 2 à 11 : toutes tiennent la règle (C 54,2-59,4 s et 77,9-83,7 s ; part 0,545-0,555).
- `cargo test --release` : 8/8 (AG) et 4/4 (`ga_webster`, ignorés compris).
- Recalculés : C0 = 57,14 et 80,00 s ; W1 = 0,9944 ; W2 = 0,0279.
- Population initiale aléatoire, Webster absent de l'AG ; contraintes contrôlées pour chaque individu ; jaune 3 s et rouge intégral tirés des paramètres.

## Réserves
- **R1** W1 ne discrimine pas : le plan de Webster échoue à W1 (1,0145 ; 1,0113) et l'AG bat la grille dans 22 cas sur 22 sur ses graines ; le profil du moteur varie de 1 à 3 % d'un cycle entier au suivant ; hors échantillon à Y = 0,65, l'AG fait moins bien que le minimum de la grille avec les 11 graines (rapport 1,005-1,033, IC excluant 0 dans 8 cas). Formulation permise : « plan équivalent à Webster », pas « minimum du moteur trouvé ».
- **R2** W2 ne discrimine pas : la bande couvre 76-86 % du plateau ; C = 90 s passe W1 et échoue à W2. La preuve repose sur W3 (+13 à +48 % de retard à ±0,05 de part).
- **R3** La ligne « Résultat » d'EXP-023 omet l'écart hors échantillon (+0,58 s [0,20 ; 0,96]).
- **R4** Le plateau « à 2 % sur 50-65 s » n'est pas continu (57 s ≈ C0 : 1,024).
- **R5** σ = 10 % et mutation 1/gènes absents de la fiche d'avant run.
- **R6** À Y = 0,65, le point 60 s / 0,56 bat Webster hors échantillon d'environ 2,3 %, inexpliqué (quantification au pas de 1 s : hypothèse non vérifiée).
- **R7** (bloque tout résultat interprétable au secteur) : 3 graines pour 368 gènes, sur-ajustement attendu ; réévaluation sur ≥ 10 graines hors échantillon avec IC 95 %.
- **R8** Portée : 8 gènes, pas de plancher piéton dans ce test.
