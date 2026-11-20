"""Conversion TOML -> JSON (stdlib) : fidélité, déterminisme, refus d'écraser un .toml."""

import datetime as dt
import json

import pytest

from pipeline import params_json as pj

TOML = """
titre = "essai"
[vehicule]
longueur_m = 5.0
voies = [1, 2, 3]
[vehicule.sous]
jour = 2025-05-15
"""


def test_conversion_fidele_et_deterministe(tmp_path):
    src = tmp_path / "p.toml"
    src.write_text(TOML, encoding="utf-8")
    out = tmp_path / "sortie" / "p.json"
    txt = pj.toml_to_json(src, out)
    d = json.loads(out.read_text(encoding="utf-8"))
    assert d["vehicule"]["longueur_m"] == 5.0 and d["vehicule"]["voies"] == [1, 2, 3]
    assert d["vehicule"]["sous"]["jour"] == dt.date(2025, 5, 15).isoformat()
    assert out.read_bytes() == txt.encode("utf-8") == pj.toml_to_json(src).encode("utf-8")


def test_refuse_d_ecrire_sur_un_toml(tmp_path):
    src = tmp_path / "p.toml"
    src.write_text(TOML, encoding="utf-8")
    with pytest.raises(ValueError):
        pj.toml_to_json(src, src)
    with pytest.raises(ValueError):
        pj.toml_to_json(src, tmp_path / "autre.toml")
    assert src.read_text(encoding="utf-8") == TOML


def test_nan_et_inf_refuses(tmp_path):
    for val in ("nan", "inf", "-inf"):
        src = tmp_path / "n.toml"
        src.write_text(f"x = {val}\n", encoding="utf-8")
        out = tmp_path / "n.json"
        with pytest.raises(ValueError):
            pj.toml_to_json(src, out)
        assert not out.exists()  # rien d'écrit en cas d'erreur
