"""Télécharge les tronçons de route BD TOPO (IGN, dép. 75) par le WFS de la Géoplateforme.

Licence : Licence Ouverte 2.0 (Etalab), source data.gouv.fr (jeu « BD TOPO® », IGN). Données
seulement (GeoJSON, EPSG:2154), rien d'exécutable ni d'archive. Sortie : fichier daté dans
data/raw/bdtopo/, hash SHA-256 imprimé (à inscrire dans data/SOURCES.md).

Usage : uv run python -m pipeline.bdtopo_fetch [--date AAAA-MM-JJ]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WFS = "https://data.geopf.fr/wfs/ows"
LAYER = "BDTOPO_V3:troncon_de_route"
PROPS = (
    "cleabs,nature,importance,fictif,position_par_rapport_au_sol,etat_de_l_objet,"
    "nombre_de_voies,largeur_de_chaussee,sens_de_circulation,urbain,acces_vehicule_leger,"
    "nom_voie_ban_gauche,nom_voie_ban_droite,insee_commune_gauche,insee_commune_droite,"
    "date_modification,geometrie"
)
CQL = "insee_commune_gauche LIKE '75%' OR insee_commune_droite LIKE '75%'"
PAGE = 5000


def fetch(out: Path) -> dict:
    feats, start = [], 0
    while True:
        q = {
            "SERVICE": "WFS", "VERSION": "2.0.0", "REQUEST": "GetFeature", "TYPENAMES": LAYER,
            "OUTPUTFORMAT": "application/json", "SRSNAME": "EPSG:2154", "PROPERTYNAME": PROPS,
            "CQL_FILTER": CQL, "SORTBY": "cleabs", "COUNT": PAGE, "STARTINDEX": start,
        }  # fmt: skip
        url = WFS + "?" + urllib.parse.urlencode(q)
        with urllib.request.urlopen(url, timeout=300) as r:
            j = json.load(r)
        feats += j["features"]
        if len(j["features"]) < PAGE:
            break
        start += PAGE
    out.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({"type": "FeatureCollection", "features": feats}).encode()
    out.write_bytes(data)
    return {"n": len(feats), "octets": len(data), "sha256": hashlib.sha256(data).hexdigest()}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    a = ap.parse_args()
    print(fetch(ROOT / "data" / "raw" / "bdtopo" / f"troncon_de_route_75_{a.date}.geojson"))
