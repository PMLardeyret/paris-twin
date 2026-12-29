# S8 - Plan B : générer la population avec eqasim sur le NAS (estimation seule, 29 déc. 2026)
Rien installé ni cloné, aucun fichier enregistré ; pages, métadonnées et en-têtes HTTP lus. Complète `G6_eqasim_faisabilite_v1.md`.
**Version** : eqasim-org/eqasim-france (ex ile-de-france) v1.6.0, SHA 747e3a7e8c309c4a06e4afd98e612e1c3e054961 [API GitHub ; page releases, 14-19 oct. 2026], GPL-2.0 [G6].
**NAS** (mesuré : free, nproc, df, lscpu) : i7-14700 en VM KVM, 20 coeurs ; 22 Gio de RAM (19 disponibles), swap 8 Gio dont 3,5 pris ; 148 Go libres sur `/` ; `/tmp` en tmpfs (RAM).
**RAM publiée** : « 120GB+ » pour 100 % IDF, mainteneur, avec choix modal selon le fil [issue 374]. Sans choix modal : saturation au-delà de 10 G sur les dép. 38+73+74 (même issue). IDF à 10 % : **non trouvé**.
**Durée** : **non trouvé** (doc d'exécution, issues 374 et 206 ; article Hörl-Balac en 403, non lu). **Cache disque** : **non trouvé**.
**Disque, entrées** (Content-Length) : SIRENE 3,79 Go ; BD TOPO 8 dép. 1,39 Go ; ENTD 0,14 ; BAN 0,08 ; IRIS 0,04 ; total mesuré 5,4 Go + INSEE (non donné). 148 Go : suffisant probable (jugement, cache inconnu).

| Entrée (URL de `scripts/download.py` au tag v1.6.0) | Sans compte ni captcha (HEAD 200) | Taille |
|---|---|---|
| INSEE : RP 2022 indiv. et IRIS, MOBPRO, MOBSCO, Filosofi 2021 (2), BPE 2025, codes IRIS | oui (8/8) | non trouvé |
| ENTD 2008, 7 CSV (ministère) | oui | 140 Mo |
| IRIS 2024 (IGN) / BAN 8 dép. | oui | 42 Mo / 75 Mo |
| SIRENE : établissements, unités légales, géolocalisation (data.gouv) | oui | 2 241 / 722 / 824 Mo |
| BD TOPO 8 dép. (IGN) : l'URL vise l'édition 2022-03-15, le nom local dit 2025-12-15 | oui | 1 394 Mo |
| OSM Geofabrik, GTFS IDFM (dépôt opendatasoft) : seulement avec choix modal ou MATSim | non testé (le script n'envoie aucun identifiant) | non trouvé |

**Dépendances** : `uv` (absent du PATH ; 0.14.0 sur PyPI, version à épingler), Python >= 3.13 (NAS : 3.14.4 ; 3.13 fourni par uv), `uv.lock` = 92 paquets, environ 344 Mo de wheels. **Java absent, inutile** pour la synthèse seule (`matsim.output` commenté, choix modal désactivé dans `config.yml`) ; MATSim demande Java >= 17 et Maven [G6].
**Vetting** : étapes 1-2 partielles : synpp 1.8.1 (S. Hörl, MIT), bhepop2 2.0.2 (Tellae, CECILL-B), mobisurvstd (L. Javaudin, MIT) ; récents (< 3 mois) : mobisurvstd 1.6.0, polars 2.0.0. Mainteneurs, téléchargements : non vérifiés. Étape 3 : wheels pour tous les paquets du registre, aucun `setup.py` à l'installation. Étape 4 : non faite.
Étape 5 (champ `vulnerabilities` de PyPI, pas pip-audit) : avis sur pillow 12.3.0 (nombreux, corrigés en 13.0.0 sauf un sans version), brotli 1.2.0, brotlicffi 1.2.0.1, certifi 2026.2.25. **Verdict proposé : OK avec réserve** (environnement isolé hors dépôt, entrées officielles seules), sous réserve de l'étape 4 ; accord PM requis.
**Limite de fond** : sans choix modal, les trajets n'ont **pas de mode** ; il faut une part voiture sourcée (EMP/MOBPRO) ou MATSim. Aucun trafic extérieur à l'IDF [G6]. Ce n'est pas la population publiée (RP 2022, ENTD 2008) : le protocole gelé devrait être refait.
**Travail** (estimation de l'agent, sans source) : moins d'1 h d'écriture active (installation, config, conversion, test), hors téléchargements, runs (durée inconnue), validator et attente des accords ; au calendrier, 1 à 3 jours si tout passe.
**Étapes** : accord PM, puis 0,1 % (mesure RAM et durée), 1 %, 10 % ; fiche EXPERIENCES au-delà de 15 min, run de 2 h au plus (règle 18).
**Avant le 8 janv.** : **non garanti** ; plausible seulement pour 10 % sans choix modal, accord vers le 2 janv. et mesures à 0,1 et 1 % favorables. Le run du 4 janv. ne devrait pas en dépendre.
**Avant le 19 janv.** : **probable** pour 10 % sans choix modal (jugement) ; choix modal sur 22 Gio : non établi, déconseillé en plan B.
**Risques** : RAM (22 Gio), durée inconnue, millésime BD TOPO, étape INSEE ou data.gouv en échec, part voiture hypothétique, RAM partagée avec les autres services du NAS.
