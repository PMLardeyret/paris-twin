# S5 v1 : population synthétique Hörl et Balac 2021, récupération (ADR-010 p.21)

28 déc. 2026, data-engineer. **Non récupérée : aucun fichier de données téléchargé, rien lu avec GDAL.**

- API publique (métadonnées déjà sur disque, `mendeley_files_p3v8zmps2w_v1.json`) : les `download_url` de `meta.json` et `trips.gpkg` sont sur `data.mendeley.com` (`/public-files/datasets/p3v8zmps2w/files/<id>/file_downloaded`).
- Une requête d'un octet par fichier : **HTTP 403, `cf-mitigated: challenge`** (Cloudflare, script depuis `challenges.cloudflare.com`), sur `data.mendeley.com`, sans redirection. Hôte de stockage final inconnu. Arrêt, rien n'est contourné.
- Résumé des colonnes, effectifs, emprise, heures et modes : non fait, faute de fichiers.

## À faire par PM
Télécharger au navigateur depuis https://doi.org/10.17632/p3v8zmps2w.1 (CC BY 4.0) et déposer dans `data/raw/synpop_idf_horl_balac_2021/` :

| Fichier | Taille (o) | SHA-256 annoncé |
|---|---|---|
| `trips.gpkg` | 330 391 552 | voir `data/SOURCES.md` (b835d376...) |
| `meta.json` | 207 | voir `data/SOURCES.md` (0bb7d48a...) |

Vérification : `sha256sum trips.gpkg meta.json`.
