"""Protocole v3, ū (§ 6, ajout daté du 2 janv. 2027 pt 1) : pipeline.ubar_v3 sur données SYNTHÉTIQUES.

Incidence fabriquée ici ; aucune donnée réelle, aucun run du moteur.
"""

import json
import subprocess

import polars as pl
import pytest

from pipeline import ubar_v3 as ub

UVP = dict(ub.UVP_S6)


def _inc(rows):
    return pl.DataFrame(
        rows,
        schema={
            "seed": pl.UInt64,
            "source": pl.String,
            "classe": pl.String,
            "h_entree": pl.Int32,
            "edge_id": pl.Int32,
            "h_passage": pl.Int32,
            "n": pl.UInt64,
        },
        orient="row",
    )


def _cas_main():
    """Deux graines ; bordure (source 7) et interne ; lignes hors fenêtre (h_entree 5 et 20)."""
    return _inc(
        [
            # graine 1
            (1, "7", "car", 6, 7, 6, 10),  # tronçon de bordure sur son arête d'entrée
            (1, "7", "car", 6, 8, 6, 10),  # le même tronçon sur l'arête suivante
            (1, "7", "hgv", 19, 7, 19, 2),
            (1, "7", "hgv", 19, 8, 20, 2),  # heure de passage hors fenêtre : comptée
            (1, "interne", "motorcycle", 8, 8, 8, 4),
            (1, "interne", "bus", 5, 8, 6, 100),  # h_entree 5 : ignorée
            # graine 2
            (2, "7", "car", 6, 7, 6, 12),
            (2, "7", "car", 6, 8, 6, 12),
            (2, "interne", "motorcycle", 8, 8, 8, 6),
            (2, "7", "van", 20, 7, 20, 100),  # h_entree 20 : ignorée
        ]
    )


def test_cas_calcule_a_la_main():
    r = ub.calculer(_cas_main(), UVP, graines=2)
    # N_c (h_entree 6-19, toutes sources, toutes arêtes, toutes heures de passage, 2 graines) :
    # car 10 + 10 + 12 + 12 = 44 ; hgv 2 + 2 = 4 ; motorcycle 4 + 6 = 10.
    assert r["N_c"] == {"car": 44, "hgv": 4, "motorcycle": 10}
    # ū = (44 × 1 + 4 × 2 + 10 × 0,5) / 58 = 57 / 58
    assert r["ubar"] == pytest.approx(57.0 / 58.0, abs=1e-12)
    assert abs(r["ubar_brut"] - 57.0 / 58.0) < 1e-15
    assert r["graines"] == [1, 2]
    assert r["n_hors_fenetre"] == 200
    # variante « une fois », bordure seule (edge_id = source) : car 22, hgv 2 → (22 + 4) / 24
    v = r["variante_bordure_une_fois"]
    assert v["N_c"] == {"car": 22, "hgv": 2}
    assert v["ubar"] == pytest.approx(26.0 / 24.0)


def test_rapport_des_sommes_et_non_moyenne_des_rapports():
    inc = _inc(
        [
            (1, "interne", "car", 8, 1, 8, 1),
            (1, "interne", "hgv", 8, 1, 8, 1),  # graine 1 : ū = 1,5
            (2, "interne", "car", 8, 1, 8, 9),
            (2, "interne", "hgv", 8, 1, 8, 1),  # graine 2 : ū = 1,1
        ]
    )
    r = ub.calculer(inc, UVP)
    assert r["ubar"] == pytest.approx(14.0 / 12.0, abs=1e-12)  # et non (1,5 + 1,1) / 2 = 1,3
    assert r["ubar"] != pytest.approx(1.3)


def test_classe_inconnue_arret_jamais_un_defaut_a_1():
    inc = _inc([(1, "interne", "car", 8, 1, 8, 5), (1, "interne", "sans_classe", 8, 1, 8, 5)])
    with pytest.raises(ValueError, match="sans_classe"):
        ub.calculer(inc, UVP)
    # même hors fenêtre : arrêt (la table doit couvrir toutes les classes de l'incidence)
    inc = _inc([(1, "interne", "car", 8, 1, 8, 5), (1, "interne", "tram", 22, 1, 22, 5)])
    with pytest.raises(ValueError, match="tram"):
        ub.calculer(inc, UVP)


def test_hors_fenetre_ignore():
    base = _inc([(1, "interne", "car", 6, 1, 6, 3), (1, "interne", "hgv", 19, 1, 19, 1)])
    plus = pl.concat(
        [
            base,
            _inc([(1, "interne", "hgv", 5, 1, 6, 1000), (1, "4", "motorcycle", 20, 4, 20, 1000)]),
        ]
    )
    a, b = ub.calculer(base, UVP), ub.calculer(plus, UVP)
    assert a["ubar"] == b["ubar"] == pytest.approx(5.0 / 4.0)
    assert a["N_c"] == b["N_c"]


def test_nombre_de_graines_exige_et_fenetre_vide():
    with pytest.raises(ValueError, match="graine"):
        ub.calculer(_cas_main(), UVP, graines=10)
    with pytest.raises(ValueError, match="aucun passage"):
        ub.calculer(_inc([(1, "interne", "car", 20, 1, 20, 3)]), UVP)


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def _prop(tmp_path, pcu):
    p = tmp_path / "params_proposal.toml"
    p.write_text("[vehicle.pcu]\n" + "".join(f"{k} = {v}\n" for k, v in pcu.items()), "utf-8")
    return p


def test_proposition_lue_et_commit(tmp_path):
    p = _prop(tmp_path, UVP)
    assert ub.lire_uvp(p) == UVP
    with pytest.raises(ValueError, match="non suivie"):
        ub.commit_de(p)
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "add", p.name)
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "p")
    sha = ub.commit_de(p)
    assert len(sha) == 40
    p.write_text(p.read_text("utf-8") + "# modifié\n", "utf-8")
    with pytest.raises(ValueError, match="non commitées"):
        ub.commit_de(p)


def test_proposition_differente_du_paragraphe_6_ou_absente(tmp_path):
    with pytest.raises(ValueError, match="différente"):
        ub.lire_uvp(_prop(tmp_path, UVP | {"motorcycle": 0.3}))
    with pytest.raises(ValueError, match="différente"):
        ub.lire_uvp(_prop(tmp_path, {k: v for k, v in UVP.items() if k != "van"}))
    q = tmp_path / "vide.toml"
    q.write_text("[vehicle]\nx = 1\n", "utf-8")
    with pytest.raises(ValueError, match="absente"):
        ub.lire_uvp(q)


def test_lire_source_controle_de_p2(tmp_path):
    f = tmp_path / "offre_v3_ubar.json"
    r = ub.calculer(_cas_main(), UVP) | {"incidence_sha256": "x", "proposition_commit": "y"}
    f.write_text(json.dumps(r), "utf-8")
    doc = ub.lire_source(f, r["ubar"])
    assert doc["N_c"] == r["N_c"] and len(doc["source_sha256"]) == 64
    with pytest.raises(ValueError, match="différent"):
        ub.lire_source(f, r["ubar"] * (1 + 1e-9))
    g = tmp_path / "incomplet.json"
    g.write_text(json.dumps({"ubar": r["ubar"]}), "utf-8")
    with pytest.raises(ValueError, match="absent"):
        ub.lire_source(g, r["ubar"])
