# Plan B — bascule sur SUMO (décision NO-GO, date dans docs/STATUS.md)

> **ABANDONNÉ le 28 déc. 2026 (ADR-009 point 1).** Un NO-GO au 19 janv. 2027 ne change pas de moteur : le périmètre est réduit au secteur à flux de bordure figés. Texte conservé pour l'historique.

Déclenché par PM si, à la date du GO/NO-GO, le moteur Rust ne tient pas : somme horaire < 10 % et ≥ 55 % d'heures-capteurs de pointe en GEH < 5 avant affinage.

**La question du mémoire ne change pas.** Périmètre réaliste sous SUMO : le secteur et une couronne d'environ 1 km, flux de bordure observés ; Paris entier à 100 % de la demande sous SUMO ne tient pas dans le calendrier (le rejeu « Paris entier » devient alors une limite documentée). Seul le support des expériences change ; le moteur Rust devient un chapitre de comparaison (« un jumeau maison vs un simulateur de référence »).

## Ce qui est réutilisé tel quel
Quartier, capteurs nettoyés et appariés, splits, demande eqasim et couches, relevé terrain des feux, rapport de calage, bibliographie.

## Étapes (3 semaines, agents sim-engineer + calibration-scientist)
1. `netconvert` depuis l'extrait OSM du quartier ; regroupement des feux (`--tls.join`) ; vérifier à la main les 20-30 carrefours.
2. Charger les plans relevés (`tls_csv2SUMO.py`) ; Webster pour les autres (`tlsCycleAdaptation.py`, `tlsCoordinator.py`), débit de saturation mesuré.
3. Demande : conversion des trajets en `.rou.xml` ; `routeSampler.py` sur les comptages, bornes autour de l'a priori.
4. Routage adaptatif : `duaIterate.py` ou rerouting devices avec probabilité = p_guided.
5. Calage : même `pipeline/calib_report.py`, sorties `edgeData`.
6. GA : via TraCI ou en pilotant des fichiers `.add.xml` de programmes, population 30, générations 60 (SUMO est plus lent), sur le serveur.
7. Évaporation : réduction de la demande selon `evap_elasticity`, calée sur les JO.

## Coût
SUMO est 5 à 20 fois plus lent que le moteur natif : réduire le GA et paralléliser par graine. Tout le reste du programme est inchangé.
