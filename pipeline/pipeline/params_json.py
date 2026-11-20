"""Conversion params TOML -> JSON (décision PM F4 : crate toml refusée, côté Python seulement).

Bibliothèque standard uniquement (`tomllib`, Python >= 3.11), aucune dépendance. Le fichier de
paramètres verrouillé n'est jamais modifié : lecture seule, sortie ailleurs (refus d'écrire sur
un `.toml`). Les dates et heures TOML deviennent des CHAÎNES ISO 8601 (le JSON n'a pas de type
date : le type d'origine est perdu). `nan` et `inf` TOML sont refusés (ValueError : le JSON
standard ne les représente pas). Sortie déterministe (clés triées, UTF-8, saut de ligne final).

Usage (depuis pipeline/) :
    uv run python -m pipeline.params_json [--src ../data/params.toml]
                                          [--out ../data/processed/params.json]
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "data" / "params.toml"
OUT = ROOT / "data" / "processed" / "params.json"


def _json_default(o):
    if isinstance(o, dt.date | dt.time):  # dates TOML -> ISO 8601
        return o.isoformat()
    raise TypeError(f"type non sérialisable : {type(o).__name__}")


def toml_to_json(src: Path, out: Path | None = None) -> str:
    """Texte JSON du TOML `src` ; l'écrit dans `out` si fourni (jamais sur un fichier .toml)."""
    data = tomllib.loads(src.read_text(encoding="utf-8"))
    txt = json.dumps(
        data, ensure_ascii=False, indent=1, sort_keys=True, allow_nan=False, default=_json_default
    )
    txt += "\n"
    if out is not None:
        if out.suffix.lower() == ".toml" or out.resolve() == src.resolve():
            raise ValueError(f"refus d'écrire sur un fichier de paramètres : {out}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(txt.encode("utf-8"))
    return txt


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", type=Path, default=SRC)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args(argv)
    toml_to_json(a.src, a.out)
    print(f"{a.src} -> {a.out}")


if __name__ == "__main__":
    main()
