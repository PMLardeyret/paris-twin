# N3 : erratum sur la veille de B (v4)

sim-engineer, 2026-11-23 ; recopié le 2026-11-24 par le project-manager (le v2 est commité : règle 10, pas de modification). Remplace le paragraphe « B : non terminé en 4 h » de `N3_runs_depart5h_v2.md` sur un point : la veille est établie dans les journaux Windows (`N3_validation_v1` R1 : 22/11 18:13:03 → 23/11 09:45:27), elle n est plus « non vérifiée ».

Le garde-fou d'arrêt à 4 h (une veille `sleep 14390` en arrière-plan, puis `taskkill` sur le PID) ne s'est pas déclenché.
- Constat du 23/11 à 09:58 : son `sleep.exe` (PID 33100, créé le 22/11 à 15:55:17) **tournait encore 18 h après**. La veille de contrôle de 30 min lancée à 17:56 ne s'est terminée qu'à 09:58:14.
- Ces veilles n'ont donc pas été tuées : leur horloge n'avançait plus. C'est cohérent avec une mise en veille de la machine, non vérifiée dans les journaux Windows.
- J'ai tué ce garde-fou périmé à 09:58. Il n'a rien arrêté (sortie : date seule).
- B a tourné jusqu'au contrôle du coordinateur, le 23/11 à 09:46, et je l'ai arrêté à ce moment.
- Mur 17,9 h pour 3,2 h de CPU. Le processus n'a donc pas calculé en continu, ce qui va dans le même sens (mise en veille probable).
1. Relancer B seul, machine empêchée de se mettre en veille (par exemple `powercfg /change standby-timeout-ac 0` le temps du run, à faire par PM), avec un garde-fou fondé sur l'heure murale et non sur `sleep`.

Note validator (`P_chiffres_validation_v1.md`) : les runs B v3 et v4 sont morts sans trace, machine éveillée ; ils ne produisent aucun résultat.
