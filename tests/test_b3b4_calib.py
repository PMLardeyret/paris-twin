"""B3 / B4 (audit 2026-12-28) : doublons K3 datés du split, filtre secteur, seuils, réseau.

Données synthétiques seulement ; aucun split réel lu (conftest : fichier de split absent par
défaut, chaque test fabrique le sien dans tmp_path).
"""

import json

import polars as pl
import pytest
from test_calib_report import _metrics, _mini
from test_doublons import DAYS, counts

from pipeline import calib_report as cr
from pipeline import doublons as d
from pipeline import sensor_edges_v2 as s2
from pipeline import splits_guard as sg


def _split(tmp_path, nom, plis, tenus):
    f = tmp_path / nom
    f.write_text(
        json.dumps(
            {
                "jours": {"calage": [x.isoformat() for x in DAYS]},
                "stations": {"plis": plis, "plis_tenus_a_l_ecart": tenus},
            }
        ),
        encoding="utf-8",
    )
    return f


def _capteurs(path):
    ids = [10, 11, 12, 13, 20, 21]
    pl.DataFrame(
        {
            "kind": ["permanent"] * len(ids),
            "iu_ac": ids,
            "edge_id": [100 + i for i in ids],
            "status": ["matched"] * len(ids),
            "usable": [True] * len(ids),
            "usable_sensibilite": [True] * len(ids),
            "observe": [True] * len(ids),
        },
        schema_overrides={"iu_ac": pl.Int64},
    ).write_parquet(path)


def test_b3_roles_k3_rejoues_avec_le_split_courant(tmp_path, monkeypatch):
    """Cause de B3 : la paire 20/21, entièrement tenue à l'écart dans l'ancien split, est absente
    de la table K3 ancienne ; devenue visible, elle restait notée deux fois. Rejouée avec le split
    courant : un seul représentant, stats datées, et calib_report refuse l'ancienne version."""
    cp, sp = tmp_path / "counts.parquet", tmp_path / "se.parquet"
    counts().write_parquet(cp)
    _capteurs(sp)
    # ancien split : 20 et 21 tenues ; table K3 « v2 »
    ancien = _split(tmp_path, "ancien.json", {"0": [10, 11, 12, 13], "1": [20, 21]}, ["1"])
    monkeypatch.setattr(sg, "SPLITS", ancien)
    t_old = d.run(cp, sp, tmp_path / "doublons_k3_old.parquet")
    assert 20 not in t_old["iu_ac"].to_list() and 21 not in t_old["iu_ac"].to_list()
    s2.main(["--sensors", str(sp), "--k3", str(tmp_path / "doublons_k3_old.parquet"),
             "--out", str(tmp_path / "se_old.parquet")])  # fmt: skip
    # split courant : 20 et 21 visibles (calage), 13 tenue
    courant = _split(tmp_path, "courant.json", {"0": [10, 11, 12, 20, 21], "1": [13]}, ["1"])
    monkeypatch.setattr(sg, "SPLITS", courant)
    t = d.run(cp, sp, tmp_path / "doublons_k3_v3.parquet")
    st = json.loads((tmp_path / "doublons_k3_v3_stats.json").read_text(encoding="utf-8"))
    assert st["splits_sha256"] == sg.splits_hash(courant)
    assert (tmp_path / "doublons_k3_paires_v3.parquet").exists()
    g20 = t.filter(pl.col("groupe") == 20)
    assert g20["iu_ac"].to_list() == [20, 21] and g20["representant"].to_list() == [True, False]
    s2.main(["--sensors", str(sp), "--k3", str(tmp_path / "doublons_k3_v3.parquet"),
             "--out", str(tmp_path / "se_v3.parquet")])  # fmt: skip
    v3 = pl.read_parquet(tmp_path / "se_v3.parquet")
    assert v3.filter(pl.col("usable"))["iu_ac"].to_list() == [10, 13, 20]  # 10 : plus petit
    stv3 = json.loads((tmp_path / "se_v3_stats.json").read_text(encoding="utf-8"))
    assert stv3["splits_sha256"] == sg.splits_hash(courant)
    paires = tmp_path / "doublons_k3_paires_v3.parquet"
    # v3 : aucune paire notée deux fois, garde verte
    se3 = cr.station_edges(v3)
    k = cr.check_k3(se3, tmp_path / "se_v3.parquet", paires)
    assert k["verifie"] and k["paires_notees_deux_fois"] == 0
    # ancienne version : refus (stats d'un autre split)
    se_old = cr.station_edges(pl.read_parquet(tmp_path / "se_old.parquet"))
    with pytest.raises(ValueError, match="rôles K3 périmés"):
        cr.check_k3(se_old, tmp_path / "se_old.parquet", paires)
    # même avec des stats « à jour », la paire 20/21 notée deux fois est refusée
    (tmp_path / "se_old_stats.json").write_text(
        json.dumps({"splits_sha256": sg.splits_hash(courant)}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="notées deux fois.*20/21"):
        cr.check_k3(se_old, tmp_path / "se_old.parquet", paires)


def test_doublons_ne_reecrit_rien(tmp_path, monkeypatch):
    cp, sp = tmp_path / "counts.parquet", tmp_path / "se.parquet"
    counts().write_parquet(cp)
    _capteurs(sp)
    monkeypatch.setattr(sg, "SPLITS", _split(tmp_path, "s.json", {"0": [10, 11], "1": [12]}, ["1"]))
    out = tmp_path / "doublons_k3_v3.parquet"
    d.run(cp, sp, out)
    with pytest.raises(SystemExit, match="existe"):
        d.run(cp, sp, out)
    d.run(cp, sp, out, force=True)  # écrasement explicite seulement
    with pytest.raises(SystemExit, match="v2/v3 conservée"):
        d.run(cp, sp, tmp_path / "x.parquet", paires=d.V2[1], force=True)
    with pytest.raises(SystemExit, match="distincts"):
        d.run(cp, sp, tmp_path / "y.parquet", paires=tmp_path / "y.parquet")
    monkeypatch.setattr(sg, "SPLITS", tmp_path / "absent.json")
    with pytest.raises(SystemExit, match="splits absent"):
        d.run(cp, sp, tmp_path / "z.parquet")


def test_sensor_edges_v3_ne_reecrit_ni_v2_ni_existant(tmp_path, monkeypatch):
    sp, kp = tmp_path / "se.parquet", tmp_path / "k.parquet"
    _capteurs(sp)
    pl.DataFrame(
        {
            "iu_ac": [20, 21],
            "groupe": [20, 20],
            "en_calage": [True, True],
            "representant": [True, False],
        }
    ).write_parquet(kp)
    with pytest.raises(SystemExit, match="sensor_edges_v2.parquet conservé"):
        s2.main(["--sensors", str(sp), "--k3", str(kp), "--out", str(s2.V2)])
    o = tmp_path / "v3.parquet"
    s2.main(["--sensors", str(sp), "--k3", str(kp), "--out", str(o)])
    st = json.loads((tmp_path / "v3_stats.json").read_text(encoding="utf-8"))
    assert st["splits_sha256"] is None and "stats K3 absentes" in st["etiquette_splits"]
    with pytest.raises(SystemExit, match="existe"):
        s2.main(["--sensors", str(sp), "--k3", str(kp), "--out", str(o)])


def test_check_k3_sans_split_et_fichiers_absents(tmp_path, monkeypatch):
    se = pl.DataFrame({"iu_ac": [1, 2], "edge_id": [10, 20]})
    assert cr.check_k3(se, tmp_path / "s.parquet", tmp_path / "p.parquet")["verifie"] is False
    f = _split(tmp_path, "s.json", {"0": [1, 2], "1": [3]}, ["1"])
    monkeypatch.setattr(sg, "SPLITS", f)
    with pytest.raises(ValueError, match="sans stats K3"):
        cr.check_k3(se, tmp_path / "s.parquet", tmp_path / "p.parquet")
    (tmp_path / "s_stats.json").write_text(
        json.dumps({"splits_sha256": sg.splits_hash(f)}), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="paires K3 absentes"):
        cr.check_k3(se, tmp_path / "s.parquet", tmp_path / "p.parquet")
    pl.DataFrame({"a": [2], "b": [9]}).write_parquet(tmp_path / "p.parquet")  # 9 non notée
    assert cr.check_k3(se, tmp_path / "s.parquet", tmp_path / "p.parquet")["paires_k3"] == 1


def test_filtre_secteur_regles():
    se = pl.DataFrame({"iu_ac": [1, 1, 2, 3], "edge_id": [10, 11, 20, 30]})
    out, info = cr.filtre_secteur(se, [10, 20], "toutes")
    assert out["iu_ac"].unique().to_list() == [2]
    assert info["stations_toutes_aretes"] == 1 and info["stations_au_moins_une_arete"] == 2
    out, info = cr.filtre_secteur(se, [10, 20], "au_moins_une")
    assert sorted(out["iu_ac"].unique().to_list()) == [1, 2]
    assert info["aretes_retenues_hors_secteur"] == 1  # arête 11 de la station 1
    with pytest.raises(ValueError, match="inconnue"):
        cr.filtre_secteur(se, [10], "majorite")
    with pytest.raises(ValueError, match="aucune station"):
        cr.filtre_secteur(se, [99], "au_moins_une")


def test_seuils_par_defaut_ceux_de_claude_md():
    assert cr.SEUILS_CLAUDE == cr.Seuils(0.70, 0.60, 5.0, 2 / 3, 0.15)
    assert cr._cible(0.70, 0.70, lambda x: f"≥ {cr._pct_seuil(x)}") == "≥ 70 %"
    assert cr._cible(0.55, 0.70, lambda x: f"≥ {cr._pct_seuil(x)}") == (
        "≥ 55 % (seuil passé en option ; CLAUDE.md : ≥ 70 %)"
    )
    assert cr._pct_seuil(2 / 3) == "2/3"
    e = {"exactitude_24h": 0.6, "naive_24h": 0.1, "exactitude_pointe": 0.6, "naive_pointe": 0.1}
    fw = {"pointe": cr.POINTE, "depart": list(range(24))}
    assert cr.etat_verdict(e, fw) == "manqué" and cr.etat_verdict(e, fw, 0.55) == "atteint"


def _run(root, run_dir, *args):
    rep = root / "docs" / "B4_v1.md"
    cr.main(["--run", str(run_dir / "edges_hourly.parquet"), "--report", str(rep), *args])
    return rep.read_text(encoding="utf-8"), json.loads(_metrics(root).read_text(encoding="utf-8"))


def test_rapport_seuils_par_defaut(tmp_path, monkeypatch):
    root, run_dir, _ = _mini(tmp_path, monkeypatch)
    txt, mt = _run(root, run_dir)
    assert mt["seuils"] == mt["seuils_claude_md"]
    assert "| ≥ 70 % |" in txt and "| écart < 5 % |" in txt and "≥ 2/3 bien classés" in txt
    assert "seuil passé en option" not in txt and "Seuils de verdict passés" not in txt
    assert "secteur non choisi" in txt and "non évaluable (secteur)" in txt
    assert mt["reseau"]["chemin"] == "proc/network_paris.parquet"
    assert mt["reseau"]["somme_voies"] == 7 and mt["k3"] == {
        "verifie": False,
        "motif": "pas de fichier de splits",
    }


def test_rapport_seuils_en_option_et_reseau(tmp_path, monkeypatch):
    root, run_dir, _ = _mini(tmp_path, monkeypatch)
    net2 = root / "proc" / "net_v3.parquet"
    pl.read_parquet(root / "proc" / "network_paris.parquet").with_columns(
        lanes=pl.col("lanes") * 2
    ).write_parquet(net2)
    txt, mt = _run(
        root, run_dir, "--seuil-geh-calage", "0.55", "--seuil-somme-pct", "10",
        "--network", str(net2),
    )  # fmt: skip
    assert mt["seuils"]["geh_calage"] == 0.55 and mt["seuils"]["somme_pct"] == 10.0
    assert "≥ 55 % (seuil passé en option ; CLAUDE.md : ≥ 70 %)" in txt
    assert "écart < 10 % (seuil passé en option ; CLAUDE.md : écart < 5 %)" in txt
    assert "Seuils de verdict passés en option** : geh_calage 0.55 (CLAUDE.md 0.7)" in txt
    assert mt["reseau"]["chemin"] == "proc/net_v3.parquet" and mt["reseau"]["somme_voies"] == 14
    assert "`proc/net_v3.parquet`" in txt


def test_rapport_secteur(tmp_path, monkeypatch):
    root, run_dir, _ = _mini(tmp_path, monkeypatch)
    sect = root / "secteur.parquet"
    pl.DataFrame({"edge_id": [10]}, schema={"edge_id": pl.Int32}).write_parquet(sect)
    with pytest.raises(SystemExit):  # règle des stations obligatoire
        cr.main(["--run", str(run_dir / "edges_hourly.parquet"), "--report",
                 str(root / "x.md"), "--secteur-aretes", str(sect)])  # fmt: skip
    txt, mt = _run(root, run_dir, "--secteur-aretes", str(sect), "--secteur-stations", "toutes")
    assert mt["stations_jointes"] == 1 and mt["secteur"]["stations_retenues"] == 1
    assert mt["secteur"]["aretes_secteur"] == 1
    # station 1 seule : pointe C 300, M 150 -> écart -50 % : manqué selon l'agrégation actuelle
    assert mt["sommes_pointe"] == {"m": 750.0, "c": 1500.0}
    assert "manqué selon l'agrégation actuelle (pointe agrégée)" in txt
    assert "secteur non choisi" not in txt
    assert "du secteur (règle « toutes », 1 stations)" in txt
