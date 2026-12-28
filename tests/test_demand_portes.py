"""T1 : poids des portes par débit capteurs, repli étiqueté, total conservé, base intacte."""

import hashlib

import polars as pl
import pytest

from pipeline import demand_portes as dpt
from pipeline import demand_provisional as dp

# base régénérée le 28 déc. 2026 (soir) avec les capteurs v4 (K3 + K3_court : 1308 et 10 autres
# copies sortent, ADR-010 p.16) ; précédentes : demand/provisional_v1.parquet (V1.6),
# demand/provisional_v2.parquet, demand/provisional_v3.parquet (c1755d40, sans jumelles, K3 seule)
SHA_BASE = "e07fafc7bb375c6aea7eb1b11355df1eabb9c1cb697a7fddbfa29ab34396d33e"


def test_poids_capteurs_repli_et_etiquettes():
    voies = {"P1": 2.0, "P2": 4.0, "P3": 3.0, "P4": 0.0}
    obs = {"P1": 100.0, "P2": 100.0, "P3": 0.0, "P4": 0.0}
    n = {"P1": 3, "P2": 1, "P3": 0, "P4": 0}
    w, e = dpt.poids_capteurs(voies, obs, n)
    assert e == {"P1": "capteurs", "P2": "capteurs", "P3": "repli_voies", "P4": "inutilisable"}
    assert w["P1"] == 100.0 and w["P2"] == 100.0
    assert w["P3"] == pytest.approx(3.0 * 200.0 / 6.0)  # voies x (somme débits / somme voies)
    assert w["P4"] == 0.0


def test_poids_capteurs_sans_capteur_refuse():
    with pytest.raises(ValueError):
        dpt.poids_capteurs({"P1": 2.0}, {"P1": 0.0}, {"P1": 0})


def test_poids_portes_proportionnels_aux_capteurs_et_total_conserve(tmp_path):
    if not (dp.PROC / "network_nodes.parquet").exists() or not dp.OUT.exists():
        pytest.skip("data/processed ou demande absente")
    res = dpt.construire(dp.OUT, tmp_path / "t1.parquet", seed=7, log=lambda *_: None)
    t = dpt.tableau(res)
    cap = t.filter(pl.col("etiq_in") == "capteurs")
    part_sim = cap["ent_apres"] / cap["ent_apres"].sum()
    part_obs = cap["obs_in"] / cap["obs_in"].sum()
    assert (part_sim - part_obs).abs().max() < 0.01  # arrondi stochastique seul
    assert t.filter(pl.col("etiq_in") == "inutilisable")["ent_apres"].sum() == 0
    assert t.filter(pl.col("etiq_in") == "repli_voies").height > 0
    st = res["stats"]
    assert st["scale_factor"] == pytest.approx(
        __import__("json").loads(dp.STATS.read_text(encoding="utf-8"))["scale_factor"]
    )
    # total ext = marges identiques : écart ne vient que de l'arrondi
    assert abs(t["ent_apres"].sum() - t["ent_avant"].sum()) < 0.01 * t["ent_avant"].sum()


def test_refus_d_ecraser_la_base():
    with pytest.raises(SystemExit):
        dpt.main(["--out", str(dp.OUT), "--base", str(dp.OUT)])


def test_base_intacte():
    if not dp.OUT.exists():
        pytest.skip("base absente")
    assert hashlib.sha256(dp.OUT.read_bytes()).hexdigest() == SHA_BASE
