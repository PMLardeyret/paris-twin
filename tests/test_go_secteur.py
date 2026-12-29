"""Définitions du verdict GO du secteur (ADR-009, ADR-010 p.14) : fixtures à valeurs calculées à la
main, AVANT tout chiffre réel (sprint GO, étape d2)."""

import datetime as dt
import json
import math

import polars as pl
import pytest
from scipy import stats as sps

from pipeline import calib_report as cr
from pipeline import go_secteur as gs

D1, D2 = dt.date(2025, 1, 8), dt.date(2025, 1, 9)


def _ms(rows):
    """(iu_ac, hour, seed, m)."""
    return pl.DataFrame(rows, schema=["iu_ac", "hour", "seed", "m"], orient="row").with_columns(
        pl.col("m").cast(pl.Float64)
    )


def _od(rows):
    """(iu_ac, hour, jour, c)."""
    return pl.DataFrame(rows, schema=["iu_ac", "hour", "jour", "c"], orient="row").with_columns(
        pl.col("c").cast(pl.Float64)
    )


# Série 1 : C = 100 (j1), 300 (j2) ; M = 100 (graine 1), 200 (graine 2).
# Série 2 : C = 1 000 les deux jours ; M = 1 000.
MS = _ms([(1, 8, 1, 100), (1, 8, 2, 200), (2, 8, 1, 1000), (2, 8, 2, 1000)])
OD = _od([(1, 8, D1, 100), (1, 8, D2, 300), (2, 8, D1, 1000), (2, 8, D2, 1000)])


def test_geh_par_jour_valeurs_a_la_main():
    # graine 1 : GEH(100,100)=0 ; GEH(100,300)=14,1 ; série 2 : 0, 0 -> 3/4
    # graine 2 : GEH(200,100)=8,2 ; GEH(200,300)=6,3 ; série 2 : 0, 0 -> 2/4
    g = gs.geh_par_jour(MS, OD)
    assert g["par_graine"] == [0.75, 0.5]
    assert g["valeur"] == pytest.approx(0.625)
    sd = math.sqrt(((0.75 - 0.625) ** 2 + (0.5 - 0.625) ** 2) / 1)
    assert g["ic95"] == pytest.approx(sps.t.ppf(0.975, 1) * sd / math.sqrt(2))
    assert g["n_unites"] == 4 and g["n_series"] == 2 and g["graines"] == [1, 2]


def test_geh_moyenne_des_jours_est_une_autre_definition():
    # moyenne des jours : série 1 C = 200 ; graine 1 GEH(100,200)=8,2 non ; graine 2 : 0 oui
    gi = gs.geh_moyenne_jours(MS, OD)
    assert gi["par_graine"] == [0.5, 1.0]
    assert gi["valeur"] == pytest.approx(0.75) != gs.geh_par_jour(MS, OD)["valeur"]
    assert gi["n_unites"] == 2


def test_somme_par_heure_sur_la_moyenne_des_jours_et_jours_communs():
    od = _od([(1, 8, D1, 100), (1, 8, D2, 300), (2, 8, D1, 1000)])  # série 2 : un seul jour
    s = gs.sommes_par_heure(MS, od, [8])
    r = s["heures"][0]
    # Σ C = 200 (moyenne de 100 et 300) + 1 000 = 1 200 ; Σ M : 1 100 et 1 200
    assert r["c_somme"] == pytest.approx(1200)
    assert r["ecart_pct_par_graine"] == pytest.approx([100 * -100 / 1200, 0.0])
    assert r["ecart_pct"] == pytest.approx(-100 / 24)
    assert r["m_somme"] == pytest.approx(1150)
    assert r["geh_somme"] == pytest.approx(cr.geh(1150, 1200))
    assert (r["n_jours_min"], r["n_jours_max"]) == (1, 2)
    # R11 : seul j1 a les deux séries ; Σ C = 1 100 ; écart (1 150 − 1 100) / 1 100
    assert r["jours_communs"] == 1
    assert r["ecart_pct_jours_communs"] == pytest.approx(100 * 50 / 1100)


def test_somme_heure_par_heure_ne_se_compense_pas():
    """ADR-009 p.3 : +20 % à 8 h et −20 % à 9 h donnent 0 % agrégé, mais le critère échoue."""
    ms = _ms([(1, 8, s, 120) for s in (1, 2)] + [(1, 9, s, 80) for s in (1, 2)])
    od = _od([(1, 8, D1, 100), (1, 9, D1, 100)])
    s = gs.sommes_par_heure(ms, od, [8, 9])
    assert [r["ecart_pct"] for r in s["heures"]] == pytest.approx([20.0, -20.0])
    assert s["pointe_agregee_information"]["ecart_pct"] == pytest.approx(0.0)
    g = gs.geh_par_jour(ms, od)
    v = gs.verdict(g, s, gs.SEUILS_GO, 10, False)
    assert v["somme_go"] is False and v["go"] is False and v["libelle"] == "NO-GO"
    assert v["heures_somme_hors_seuil_go"] == [8, 9]


def _s(ecarts, ic=0.1):
    return {
        "heures": [
            {"hour": h, "evaluable": True, "ecart_pct": e, "ecart_pct_ic95": ic}
            for h, e in zip(gs.POINTE if hasattr(gs, "POINTE") else cr.POINTE, ecarts, strict=False)
        ]
    }


def _g(p, ic=0.01):
    return {"valeur": p, "ic95": ic}


def test_seuils_du_go_bornes():
    sg = gs.SEUILS_GO
    assert (sg.somme_pct, sg.geh) == (10.0, 0.55)  # PROGRAMME.md l. 47
    assert (gs.CRITERES_CLAUDE.somme_pct, gs.CRITERES_CLAUDE.geh) == (5.0, 0.70)
    ok = gs.verdict(_g(0.55), _s([9.99, -9.99, 0, 0, 0]), sg, 10, False)
    assert ok["go"] is True and ok["libelle"] == "GO"
    assert ok["somme_claude_md"] is False and ok["geh_claude_md"] is False
    assert gs.verdict(_g(0.5499), _s([0] * 5), sg, 10, False)["go"] is False
    assert gs.verdict(_g(0.9), _s([10.0, 0, 0, 0, 0]), sg, 10, False)["go"] is False  # strict
    # option : seuils passés en argument
    assert gs.verdict(_g(0.5), _s([0] * 5), gs.SeuilsGO(10, 0.5), 10, False)["go"] is True


def test_verdict_provisoire_sensibilite_et_non_evaluable():
    s = _s([0] * 5)
    assert gs.verdict(_g(0.9), s, gs.SEUILS_GO, 2, False)["libelle"] == (
        "GO PROVISOIRE (2 graines < 10)"
    )
    v = gs.verdict(_g(0.9), s, gs.SEUILS_GO, 10, True)
    assert v["go"] is None and v["libelle"].startswith("SENSIBILITÉ")
    s["heures"][0] = {"hour": 8, "evaluable": False, "n_series": 0}
    assert gs.verdict(_g(0.9), s, gs.SEUILS_GO, 10, False)["evaluable"] is False


def test_robustesse_ic():
    v = gs.verdict(_g(0.56, 0.02), _s([9.5] * 5, ic=1.0), gs.SEUILS_GO, 10, False)
    assert v["go"] is True and not v["geh_robuste_ic95"] and not v["somme_robuste_ic95"]
    v = gs.verdict(_g(0.70, 0.02), _s([2.0] * 5, ic=1.0), gs.SEUILS_GO, 10, False)
    assert v["geh_robuste_ic95"] and v["somme_robuste_ic95"]
    v = gs.verdict(_g(0.70, float("nan")), _s([2.0] * 5), gs.SEUILS_GO, 1, False)
    assert not v["geh_robuste_ic95"]  # IC indisponible : jamais « stable »


def test_series_reduites_aux_aretes_du_secteur_bb_r3():
    se = pl.DataFrame({"iu_ac": [1, 1, 2, 3], "edge_id": [10, 99, 20, 98]})
    ser = gs.series_secteur(se, [10, 20, 30])
    assert ser.rows() == [(1, 10), (2, 20)]  # 99 hors secteur retirée, station 3 absente
    sim = pl.DataFrame(
        {"edge_id": [10, 20, 99], "hour": [8] * 3, "seed": [1] * 3, "flow_veh": [100, 50, 9000]}
    )
    ms = gs.sim_series(sim, ser)
    assert ms.filter(pl.col("iu_ac") == 1)["m"].to_list() == [100.0]
    with pytest.raises(ValueError, match="sans valeur simulée"):
        gs.sim_series(sim.filter(pl.col("edge_id") != 20), ser)


def test_moyenne_simple_des_aretes_jamais_une_somme():
    ser = pl.DataFrame({"iu_ac": [1, 1], "edge_id": [10, 11]})
    sim = pl.DataFrame(
        {"edge_id": [10, 11], "hour": [8, 8], "seed": [1, 1], "flow_veh": [100, 300]}
    )
    assert gs.sim_series(sim, ser)["m"].to_list() == [200.0]


def test_obs_jours_ne_lit_que_les_jours_heures_et_lignes_usable(tmp_path):
    rows = [
        (1, dt.datetime(2025, 1, 8, 8), 100.0, True),
        (1, dt.datetime(2025, 1, 8, 8, 0), 300.0, True),  # doublon horaire : moyenne
        (1, dt.datetime(2025, 1, 8, 12), 999.0, True),  # hors pointe
        (1, dt.datetime(2025, 1, 9, 8), 999.0, True),  # jour hors calage
        (1, dt.datetime(2025, 1, 8, 9), 999.0, False),  # non usable
        (2, dt.datetime(2025, 1, 8, 8), 999.0, True),  # station non demandée
    ]
    p = tmp_path / "c.parquet"
    pl.DataFrame(
        rows, schema=["iu_ac", "t_start_local", "q", "usable"], orient="row"
    ).write_parquet(p)
    od = gs.obs_jours(p, [1], [D1], [8, 9])
    assert od.rows() == [(1, 8, D1, 200.0)]


def test_distances_aval_et_series_pres_des_entrees():
    # chaîne 1 -> 2 -> 3 -> 4 -> 5 ; arête 9 isolée ; entrée = arête 1 (distance 0)
    net = pl.DataFrame(
        {"edge_id": [1, 2, 3, 4, 5, 9], "u": [0, 1, 2, 3, 4, 50], "v": [1, 2, 3, 4, 5, 51]}
    )
    d = gs.distances_aval(net, [1, 2, 3, 4, 5, 9], [1])
    assert d == {1: 0, 2: 1, 3: 2, 4: 3, 5: 4}
    ser = pl.DataFrame({"iu_ac": [10, 20, 30, 30], "edge_id": [4, 5, 9, 2]})
    assert gs.series_pres_entrees(ser, d, 3) == [10, 30]  # 30 : une arête à 1 suffit
    assert gs.distances_aval(net, [2, 3], [1]) == {}  # entrée hors du sous-réseau


def test_jumelles_de_composante_k3():
    paires = pl.DataFrame({"a": [1, 2, 7], "b": [2, 3, 8]})
    assert gs.jumelles_de({1}, paires, {2, 3, 7, 8}) == {2, 3}
    assert gs.jumelles_de({9}, paires, {2, 3}) == set()


def test_bloc_go_et_rendu():
    sim = pl.DataFrame(
        {
            "edge_id": [10, 20] * 10,
            "hour": [h for h in cr.POINTE for _ in range(2)] * 2,
            "seed": [1] * 10 + [2] * 10,
            "flow_veh": [100, 1000] * 10,
        }
    )
    ser = pl.DataFrame({"iu_ac": [1, 2], "edge_id": [10, 20]})
    od = _od([(i, h, D1, c) for h in cr.POINTE for i, c in ((1, 100), (2, 1000))])
    b = gs.bloc_go(sim, ser, od, cr.POINTE, pres_entrees=[1], jumelles_hors_score=[])
    assert b["verdict"]["libelle"] == "GO PROVISOIRE (2 graines < 10)"
    assert b["geh_par_jour"]["valeur"] == 1.0 and b["geh_par_jour"]["n_unites"] == 10
    la = b["lignes_a_part"][0]
    assert la["series"] == [1] and la["reste"]["n_series"] == 1
    assert b["lignes_a_part"][1]["sous_ensemble"] == {"n_series": 0}
    md = gs.render(b, {"fichiers_txt": "x", "series_aretes": [[1, [10]], [2, [20]]]})
    assert "**GO PROVISOIRE" in md and "| 1 | 10 |" in md and "Pointe agrégée (information" in md
    assert "nan" not in md


def test_options_go_par_defaut_egales_au_programme():
    g = cr.GoOptions()
    assert (g.seuil_somme_pct, g.seuil_geh) == (gs.SEUILS_GO.somme_pct, gs.SEUILS_GO.geh)
    assert g.series_attendues == gs.SERIES_ATTENDUES == 27  # ADR-010 p.16


# ----------------------------------------------------------------------------- refus de build


def _prov_go(tmp_path, monkeypatch, **over):
    """Run, réseau, bordure, arêtes simulées et secteur jouets, cités avec leur empreinte."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(cr, "PROC", tmp_path)
    net = tmp_path / "net.parquet"
    pl.DataFrame({"edge_id": [1, 2], "u": [0, 1], "v": [1, 2]}).write_parquet(net)
    bord = tmp_path / "bord.parquet"
    pl.DataFrame({"edge_id": [1], "hour": [8]}).write_parquet(bord)
    simu = tmp_path / "simu.parquet"
    pl.DataFrame({"edge_id": [1, 2]}).write_parquet(simu)
    score = tmp_path / "score.parquet"
    pl.DataFrame({"edge_id": [2]}).write_parquet(score)
    run = tmp_path / "run" / "edges_hourly.parquet"
    run.parent.mkdir()

    def cite(p):
        return {"name": p.name, "sha256": cr._sha256(p, None)}

    toml = tmp_path / "params.toml"
    toml.write_text("[a]\nb = 1\n", encoding="utf-8")
    monkeypatch.setattr(cr, "PARAMS_TOML", toml)
    raw = {
        "network": cite(net),
        "border_flows": cite(bord),
        "sector_edges": cite(simu),
        "params": {"name": "params.json", "sha256": cr.params_officiels_sha256()},
        "params_fixture": False,
        "signal_plans": {"name": "feux.parquet", "sha256": cr.FEUX_GO_SHA256},
        "signal_plans_label": cr.FEUX_GO_LABEL,
        "signal_plan_labels": [[cr.FEUX_GO_LABEL, 92]],
        "start_h": 6,
        "hours": 14,
        "drain_h": 1.0,
        "seeds": list(range(1, 11)),
        "trips": cr.GO_DEMANDE_NOM,
        "trips_sha256": cr.GO_DEMANDE_SHA256,
        "static_assign": {
            "cfg": {"bpr_alpha": 0.15, "bpr_beta": 4.0, "rel_gap": 0.001, "max_iterations": 100},
            "bpr_source": "BPR 1964, signes PM : ADR-010 p.25",
        },
    }
    raw.update(over)
    (run.parent / cr.PROV_DEMANDE).write_text(json.dumps(raw), encoding="utf-8")
    return run, net, score


def _pre(run, net, score, **kw):
    args = {
        "go": cr.GoOptions(),
        "run": run,
        "hash0": "h",
        "secteur": score,
        "regle": "au_moins_une",
        "prov_dem": {"statut": "verifiee", "motif": None},
        "ctx": {"demande": {"lie_au_run": True}},
        "network": net,
    }
    args.update(kw)
    return cr.go_preconditions(**args)


def test_preconditions_go_acceptees(tmp_path, monkeypatch):
    run, net, score = _prov_go(tmp_path, monkeypatch)
    c = _pre(run, net, score)
    assert c["aretes_score"] == [2] and c["sensibilite"] is False
    assert _pre(run, net, score, go=None) is None
    run2, net2, score2 = _prov_go(tmp_path / "b", monkeypatch, border_k=2.3)
    assert _pre(run2, net2, score2)["sensibilite"] is True


@pytest.mark.parametrize(
    ("over", "motif"),
    [
        ({"border_k": 2.3}, "--border-k"),
        ({"params": {"name": "params_sens_offre_s2000.json", "sha256": "0" * 64}}, "paramètres"),
        ({"params": None}, "paramètres"),
        ({"params_fixture": True}, "paramètres"),
        ({"signal_plans": None, "signal_plans_label": None, "signal_plan_labels": []}, "feux"),
        ({"signal_plans": {"name": "f", "sha256": "1" * 64}}, "feux"),
        ({"signal_plans_label": "reference_synthetique_B"}, "feux"),
        ({"signal_plan_labels": [[cr.FEUX_GO_LABEL, 90], ["reconstructed", 2]]}, "feux"),
        ({"start_h": 7}, "fenêtre"),
        ({"hours": 12}, "fenêtre"),
        ({"start_h": None}, "fenêtre"),
        # V6-B1 : demande, affectation, graines, vidange du protocole gelé (ADR-010 p.24-26)
        ({"trips_sha256": "0d6be089" + "0" * 56}, "demande autre que la v2 gelée"),
        ({"trips_sha256": None}, "demande autre que la v2 gelée"),
        ({"static_assign": None}, "affectation hors protocole (sans --static-assign"),
        ({"static_assign": {"cfg": {"bpr_alpha": 0.15, "bpr_beta": 5.0}}}, "β = 5.0"),
        ({"static_assign": {"cfg": {"bpr_alpha": 0.2, "bpr_beta": 4.0}}}, "α = 0.2"),
        ({"seeds": [1, 2, 3]}, "3 graines < 10"),
        ({"seeds": [1] * 10}, "1 graines < 10"),
        ({"drain_h": 0.5}, "vidange 0.5 h"),
        ({"drain_h": None}, "vidange None h"),
    ],
)
def test_b1_hors_entrees_figees_sensibilite_sans_verdict(tmp_path, monkeypatch, over, motif):
    """S2E-B1 : paramètres non officiels, feux autres que la référence A, fenêtre (R6) ou
    `--border-k` : SENSIBILITÉ, jamais GO / NO-GO."""
    run, net, score = _prov_go(tmp_path, monkeypatch, **over)
    c = _pre(run, net, score)
    assert c["sensibilite"] is True
    assert any(motif in m for m in c["sensibilite_motifs"])
    v = gs.verdict(_g(0.9), _s([0] * 5), gs.SEUILS_GO, 10, c["sensibilite_motifs"])
    assert v["go"] is None and v["libelle"].startswith("SENSIBILITÉ (")
    assert motif in v["libelle"] and "GO /" in v["libelle"]


def test_b1_seuils_en_option_et_params_officiels_reels(tmp_path, monkeypatch):
    run, net, score = _prov_go(tmp_path, monkeypatch)
    c = _pre(run, net, score, go=cr.GoOptions(seuil_geh=0.5))
    assert c["sensibilite_motifs"] == ["seuils passés en option"]  # R5
    # le toml modifié change l'empreinte officielle : le run cesse d'être officiel
    cr.PARAMS_TOML.write_text("[a]\nb = 2\n", encoding="utf-8")
    assert any("paramètres" in m for m in _pre(run, net, score)["sensibilite_motifs"])
    monkeypatch.undo()
    # vrai fichier verrouillé : params.json livré = conversion de params.toml (lecture seule)
    if cr.PARAMS_TOML.exists() and (cr.PROC / "params.json").exists():
        assert cr.params_officiels_sha256() == cr._sha256(cr.PROC / "params.json", None)


@pytest.mark.parametrize(
    ("kw", "motif"),
    [
        ({"hash0": None}, "splits"),
        ({"regle": "toutes"}, "au_moins_une"),
        ({"secteur": None}, "au_moins_une"),
        ({"prov_dem": {"statut": "non_verifiable", "motif": "x"}}, "non vérifiée"),
        ({"ctx": {"demande": {"lie_au_run": False}}}, "lie_au_run"),
    ],
)
def test_preconditions_go_refus(tmp_path, monkeypatch, kw, motif):
    run, net, score = _prov_go(tmp_path, monkeypatch)
    with pytest.raises(ValueError, match=motif):
        _pre(run, net, score, **kw)


def test_preconditions_go_fichiers_du_run(tmp_path, monkeypatch):
    run, net, score = _prov_go(tmp_path, monkeypatch, border_flows=None)
    with pytest.raises(ValueError, match="border_flows"):
        _pre(run, net, score)
    run, net, score = _prov_go(tmp_path / "b", monkeypatch)
    autre = tmp_path / "b" / "autre.parquet"
    pl.DataFrame({"edge_id": [9]}).write_parquet(autre)
    with pytest.raises(ValueError, match="réseau du run"):
        _pre(run, autre, score)
    with pytest.raises(ValueError, match="empreinte"):
        _pre(run, net, score, go=cr.GoOptions(bordure=autre))
    with pytest.raises(ValueError, match="hors du sous-réseau"):
        _pre(run, net, autre)


def _split(tmp_path, monkeypatch):
    from pipeline import splits_guard as sg

    split = {
        "jours": {"calage": ["2025-01-08"], "validation": ["2025-01-09"]},
        "stations": {
            "plis": {"1": [1, 2, 3], "4": [8], "14": [9]},
            "plis_tenus_a_l_ecart": ["4", "14"],
            "plis_hors_score": ["14"],
        },
    }
    f = tmp_path / "split.json"
    f.write_text(json.dumps(split), encoding="utf-8")
    monkeypatch.setattr(sg, "SPLITS", f)
    paires = tmp_path / "paires.parquet"
    pl.DataFrame({"a": [3], "b": [9]}).write_parquet(paires)  # 3 jumelle d'une hors score
    return paires


def _counts_go(tmp_path, monkeypatch, ids, jour=None):
    jour = jour or dt.datetime(2025, 1, 8)
    counts = tmp_path / "counts_go.parquet"
    rows = [(i, jour.replace(hour=h), 100.0, True) for i in ids for h in cr.POINTE]
    pl.DataFrame(
        rows, schema=["iu_ac", "t_start_local", "q", "usable"], orient="row"
    ).write_parquet(counts)
    monkeypatch.setattr(cr, "COUNTS", counts)
    return counts


def test_go_series_controles(tmp_path, monkeypatch):
    paires = _split(tmp_path, monkeypatch)
    _counts_go(tmp_path, monkeypatch, [1, 2, 3])
    se = pl.DataFrame({"iu_ac": [1, 2, 3], "edge_id": [10, 20, 30]})
    ctx = {"aretes_score": [10, 20, 30]}
    c = cr.go_series(ctx, se, [D1], paires, tmp_path / "s", cr.GoOptions(series_attendues=3))
    assert c["ids"] == [1, 2, 3] and c["hors_score"] == {9}
    assert c["series_sans_donnee_calage"] == []
    with pytest.raises(ValueError, match="3 séries mesurées dans le secteur .* 27 annoncées"):
        cr.go_series(ctx, se, [D1], paires, tmp_path / "s", cr.GoOptions())
    with pytest.raises(ValueError, match="jour hors du lot de calage"):
        cr.go_series(ctx, se, [D2], paires, tmp_path / "s", cr.GoOptions(series_attendues=3))
    se8 = pl.DataFrame({"iu_ac": [1, 8], "edge_id": [10, 20]})  # 8 : tenue
    with pytest.raises(ValueError, match="interdites"):
        cr.go_series(ctx, se8, [D1], paires, tmp_path / "s", cr.GoOptions(series_attendues=2))
    assert gs.jumelles_de(c["hors_score"], pl.read_parquet(paires), set(c["ids"])) == {3}


def test_go_series_serie_sans_donnee_sort_du_score(tmp_path, monkeypatch):
    """ADR-010 p.16 (V-B2) : une série appariée sans observation `usable` en pointe des jours de
    calage n'est pas mesurable ; le garde-fou compte les séries mesurées, pas les appariées."""
    paires = _split(tmp_path, monkeypatch)
    counts = _counts_go(tmp_path, monkeypatch, [1, 3])  # 2 : aucune donnée en calage
    d = pl.read_parquet(counts)
    extra = pl.DataFrame(  # 2 a des données hors pointe ou non usable : toujours non mesurable
        {
            "iu_ac": [2, 2],
            "t_start_local": [dt.datetime(2025, 1, 8, 3), dt.datetime(2025, 1, 8, 8)],
            "q": [100.0, 100.0],
            "usable": [True, False],
        }
    )
    pl.concat([d, extra]).write_parquet(counts)
    se = pl.DataFrame({"iu_ac": [1, 2, 3], "edge_id": [10, 20, 30]})
    ctx = {"aretes_score": [10, 20, 30]}
    c = cr.go_series(ctx, se, [D1], paires, tmp_path / "s", cr.GoOptions(series_attendues=2))
    assert c["ids"] == [1, 3] and c["series_appariees"] == [1, 2, 3]
    assert c["series_sans_donnee_calage"] == [2]
    assert sorted(c["ser"]["iu_ac"].to_list()) == [1, 3]
    with pytest.raises(ValueError, match="2 séries mesurées .* sans donnée : \\[2\\]"):
        cr.go_series(ctx, se, [D1], paires, tmp_path / "s", cr.GoOptions(series_attendues=3))


def test_check_k3_paires_datees(tmp_path, monkeypatch):
    from pipeline import splits_guard as sg

    _split(tmp_path, monkeypatch)
    h = sg.splits_hash()
    sens = tmp_path / "capteurs.parquet"
    paires = tmp_path / "paires.parquet"
    se = pl.DataFrame({"iu_ac": [1], "edge_id": [10]})
    st = cr.sensors_stats_path(sens)
    st.write_text(json.dumps({"splits_sha256": h}), encoding="utf-8")
    assert cr.check_k3(se, sens, paires)["paires_datees"] is False
    st.write_text(json.dumps({"splits_sha256": h, "k3_stats": "k3.json"}), encoding="utf-8")
    with pytest.raises(ValueError, match="absentes"):
        cr.check_k3(se, sens, paires)
    k3 = tmp_path / "k3.json"
    k3.write_text(json.dumps({"splits_sha256": h, "fichier_paires": "autre"}), encoding="utf-8")
    with pytest.raises(ValueError, match="non citées"):
        cr.check_k3(se, sens, paires)
    k3.write_text(json.dumps({"splits_sha256": "0", "fichier_paires": paires.name}), "utf-8")
    with pytest.raises(ValueError, match="périmées"):
        cr.check_k3(se, sens, paires)
    k3.write_text(json.dumps({"splits_sha256": h, "fichier_paires": paires.name}), "utf-8")
    assert cr.check_k3(se, sens, paires)["paires_datees"] is True


def test_cli_go_options(monkeypatch):
    seen = {}
    monkeypatch.setattr(cr, "build", lambda *a, **k: seen.update(k))
    cr.main(["--go-secteur", "--go-seuil-geh", "0.6"])
    assert seen["go"] == cr.GoOptions(seuil_geh=0.6)
    cr.main([])
    assert seen["go"] is None


def test_go_bloc_bout_en_bout_sur_fixture(tmp_path, monkeypatch):
    """go_bloc : lecture des comptages par jour, entrées, jumelles, empreintes, rendu."""
    from pipeline import splits_guard as sg

    run, net, score = _prov_go(tmp_path, monkeypatch)
    paires = _split(tmp_path, monkeypatch)
    counts = tmp_path / "counts.parquet"
    rows = [(i, dt.datetime(2025, 1, 8, h), 100.0 * i, True) for i in (1, 3) for h in cr.POINTE]
    rows.append((1, dt.datetime(2025, 1, 9, 8), 9999.0, True))  # jour de validation : jamais lu
    pl.DataFrame(
        rows, schema=["iu_ac", "t_start_local", "q", "usable"], orient="row"
    ).write_parquet(counts)
    monkeypatch.setattr(cr, "COUNTS", counts)
    run.write_bytes(b"x")
    ctx = cr.go_preconditions(
        cr.GoOptions(),
        run,
        sg.splits_hash(),
        score,
        "au_moins_une",
        {"statut": "verifiee", "motif": None},
        {"demande": {"lie_au_run": True}},
        net,
    )
    se = pl.DataFrame({"iu_ac": [1, 3], "edge_id": [2, 2]})
    go = cr.GoOptions(series_attendues=2)
    ctx = cr.go_series(ctx, se, [D1], paires, tmp_path / "capteurs.parquet", go)
    (tmp_path / "capteurs.parquet").write_bytes(b"c")
    sim = pl.DataFrame(
        {"edge_id": [2] * 5, "hour": cr.POINTE, "seed": [1] * 5, "flow_veh": [200] * 5}
    )
    b, md = cr.go_bloc(ctx, sim, net, go)
    assert b["jours_calage"] == 1 and b["lie_au_run"] is True
    assert b["entrees_observees"] == [1]
    # arête 2 à 1 arête en aval de l'entrée 1 : les deux séries sont « près d'une entrée »
    assert b["lignes_a_part"][0]["series"] == [1, 3]
    assert b["lignes_a_part"][1]["series"] == [3]  # jumelle de la hors score 9
    assert b["series_aretes"] == [[1, [2]], [3, [2]]]
    assert b["fichiers_sha256"]["bordure"]["sha256"] == cr._sha256(tmp_path / "bord.parquet", None)
    # série 1 : M = 200 contre C = 100 (GEH 8,2) ; série 3 : 200 contre 300 (GEH 6,3)
    assert b["geh_par_jour"]["valeur"] == 0.0 and b["geh_par_jour"]["n_unites"] == 10
    assert b["sommes"]["heures"][0]["c_somme"] == pytest.approx(400.0)
    assert "NO-GO PROVISOIRE (1 graines < 10)" in md and "`lie_au_run` = vrai" in md
    assert "SENSIBILITÉ" not in md and cr.FEUX_GO_SHA256 in md


# ----------------------------------------------------------------------------- V-B3 : texte du rapport


def test_vb3_cause6_suit_les_entrees_du_run():
    ent = {
        "params": "params.json",
        "params_fixture": False,
        "feux": "feux_secteur_refA_v1.parquet",
        "feux_label": "reference_synthetique_A",
        "feux_labels": [["reference_synthetique_A", 92]],
    }
    t = cr.cause6_txt(ent)
    assert "feux_secteur_refA_v1.parquet" in t and "reference_synthetique_A : 92" in t
    assert "`params.json` cités par le run" in t and "fixture" not in t
    # run sans plans externes ni provenance : ancien texte, inchangé
    old = cr.cause6_txt({})
    assert old.startswith("6. **Feux `reconstructed`**") and "fixture de test" in old
    t2 = cr.cause6_txt({"params": "params.json", "params_fixture": False})
    assert "reconstructed" in t2 and "fixture" not in t2


def test_vb3_provenance_cite_les_entrees(tmp_path):
    trips = tmp_path / "t.parquet"
    trips.write_bytes(b"t")
    run = tmp_path / "edges_hourly.parquet"
    run.write_bytes(b"r")
    prov = {
        "schema": cr.SCHEMA_PROV,
        "statut": "termine",
        "out_sha256": cr._sha256(run, None),
        "demand_kind": "trips",
        "trips_sha256": cr._sha256(trips, None),
        "params": {"name": "params.json", "sha256": "a" * 64},
        "params_fixture": False,
        "sector_edges": {"name": "secteur.parquet", "sha256": "b" * 64},
        "signal_plans": {"name": "feux.parquet", "sha256": "c" * 64},
        "signal_plans_label": "reference_synthetique_A",
        "signal_plan_labels": [["reference_synthetique_A", 92]],
    }
    (tmp_path / cr.PROV_DEMANDE).write_text(json.dumps(prov), encoding="utf-8")
    e = cr.run_demand_provenance(run, trips)["entrees"]
    assert e["params"] == "params.json" and e["params_fixture"] is False
    assert e["secteur"] == "secteur.parquet" and e["feux"] == "feux.parquet"
    assert e["feux_labels"] == [["reference_synthetique_A", 92]]


# ----------------------------------------------------------------------------- V6-B1 / V6-B2


def test_v6b1_epingles_du_protocole_gele():
    """Épingles en dur = S6_protocole_go_v2 (demande sans Rivoli, BPR signés, 10 graines, 1 h)."""
    assert cr.GO_DEMANDE_SHA256 == (
        "c52027fd7dab4ae7d79c2a8e71156e2225b395f5889cb6d02e700e484850bbec"
    )
    assert (cr.GO_BPR_ALPHA, cr.GO_BPR_BETA) == (0.15, 4.0)
    assert cr.GO_GRAINES_MIN == gs.GRAINES_MIN == 10 and cr.GO_DRAIN_H == 1.0
    dem = cr.ROOT / "demand" / cr.GO_DEMANDE_NOM
    if dem.exists():  # fichier local, absent en CI
        assert cr._sha256(dem, None) == cr.GO_DEMANDE_SHA256


def test_v6b1_variante_rivoli_sans_verdict(tmp_path, monkeypatch):
    """La variante AVEC Rivoli (couches v1) ne reçoit jamais de verdict, même via --demande."""
    sha_v1 = "0d6be089299231e5c6eb279d772d694237f2e670d7f9989619c5ba18c7a0e037"
    run, net, score = _prov_go(
        tmp_path, monkeypatch, trips="provisional_couches_v1.parquet", trips_sha256=sha_v1
    )
    c = _pre(run, net, score)
    attendu = (
        "demande autre que la v2 gelée (`provisional_couches_v1.parquet` 0d6be089, attendu "
        "`provisional_couches_v2.parquet` c52027fd)"
    )
    assert c["sensibilite_motifs"] == [attendu]
    v = gs.verdict(_g(0.9), _s([0] * 5), gs.SEUILS_GO, 10, c["sensibilite_motifs"])
    assert v["go"] is None


def _etats_fixture():
    ser = pl.DataFrame({"iu_ac": [1, 1, 2, 3], "edge_id": [10, 11, 20, 30]})
    j1, j2 = dt.date(2025, 1, 8), dt.date(2025, 1, 9)
    rows = []
    for h in (8, 9):
        rows += [(1, h, j1, 0.40), (1, h, j2, 0.10)]  # série 1 : saturé un jour sur deux
        rows += [(2, h, j1, 0.05), (2, h, j2, 0.05)]  # série 2 : fluide
        rows += [(3, h, j1, 0.0), (3, h, j2, 0.0)]  # série 3 : pas d'occupation publiée
    rows.append((2, 12, j1, 0.9))  # hors pointe : jamais lu
    ok = pl.DataFrame(rows, schema=["iu_ac", "hour", "jour", "k"], orient="row")
    sim = pl.DataFrame(
        {
            "edge_id": [10, 11, 20, 30] * 2 * 2,
            "hour": [8] * 4 + [9] * 4 + [8] * 4 + [9] * 4,
            "seed": [1] * 8 + [2] * 8,
            # série 1 : arêtes 0,10 et 0,30 -> 0,20 (pré-saturé) ; série 2 : 0,05 (fluide)
            "occupancy": [0.10, 0.30, 0.05, 0.6] * 4,
        }
    )
    return sim, ser, ok


def test_v6b2_etats_information_definition():
    sim, ser, ok = _etats_fixture()
    e = cr.etats_information(sim, ser, ok, [8, 9])
    assert e["series_avec_occupation"] == [1, 2] and e["series_sans_occupation"] == [3]
    assert e["jours_calage"] == 2
    oj, om, sm = e["obs_heures_jours"], e["obs_moyenne_jours"], e["sim_moyenne_graines"]
    assert oj["n"] == 8 and oj["non_fluide"] == pytest.approx(0.25) and oj["sature"] == 0.25
    # moyenne des jours : série 1 = 0,25 (pré-saturé), série 2 fluide
    assert om["n"] == 4 and om["pre_sature"] == 0.5 and om["sature"] == 0.0
    assert sm["n"] == 4 and sm["pre_sature"] == 0.5 and e["sim_occ_max"] == pytest.approx(0.2)
    cj, cm = e["comparaison_heures_jours"], e["comparaison_moyenne_jours"]
    # heures-jours : 4 fluides obs (série 2) bien classés, 2 saturés mal, 2 fluides (série 1) mal
    assert cj["n"] == 8 and cj["exactitude"] == 0.5 and cj["reference_toujours_fluide"] == 0.75
    assert (cj["non_fluides_bien_classes"], cj["non_fluides_observes"]) == (0, 2)
    assert cm["exactitude"] == 1.0 and cm["reference_toujours_fluide"] == 0.5
    assert e["part_non_fluide_par_heure"][8] == {
        "obs_jours": 0.25,
        "obs_moyenne_jours": 0.5,
        "sim": 0.5,
    }
    md = cr.etats_information_md(e)
    assert "INFORMATION, sans effet sur le verdict" in md and "toujours fluide" in md


def test_v6b2_etats_sans_effet_sur_le_verdict():
    """Le verdict ne reçoit jamais les états : signature de `verdict` sans occupation."""
    import inspect

    assert "occ" not in " ".join(inspect.signature(gs.verdict).parameters)
    assert "occ" not in " ".join(inspect.signature(gs.bloc_go).parameters)
    src = inspect.getsource(cr.build)
    assert src.index("go_bloc(go_ctx") < src.index("etats_information(sim")


def test_v6b2_obs_occ_jours_lit_k_en_pourcent(tmp_path):
    counts = tmp_path / "c.parquet"
    pl.DataFrame(
        {
            "iu_ac": [1, 1, 1, 2],
            "t_start_local": [
                dt.datetime(2025, 1, 8, 8),
                dt.datetime(2025, 1, 8, 9),
                dt.datetime(2025, 1, 9, 8),  # jour non demandé
                dt.datetime(2025, 1, 8, 8),
            ],
            "k": [20.0, 40.0, 99.0, 5.0],
            "usable": [True, True, True, False],
        }
    ).write_parquet(counts)
    o = cr.obs_occ_jours(counts, [1, 2], [dt.date(2025, 1, 8)], [8, 9])
    assert o.rows() == [(1, 8, dt.date(2025, 1, 8), 0.2), (1, 9, dt.date(2025, 1, 8), 0.4)]
