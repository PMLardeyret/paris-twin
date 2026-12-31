"""P4-nuit-1 : incertitude sur la demande, sur données SYNTHÉTIQUES seulement."""

from pathlib import Path

import numpy as np
import polars as pl
import pytest

from pipeline import incertitude_demande as inc

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine" / "target" / "release" / "cli"
FIXTURE = ROOT / "engine" / "core" / "tests" / "data" / "params_v1.json"


def base_synthetique(n: int = 400) -> pl.DataFrame:
    rng = np.random.default_rng(0)
    return pl.DataFrame(
        {
            "origin_edge": rng.integers(0, 5, n),
            "destination_edge": rng.integers(5, 10, n),
            "depart_s": (8 * 3600 + 3600 * rng.integers(0, 2, n) + rng.integers(0, 3600, n)).astype(
                np.int32
            ),
        }
    )


def test_tirage_deterministe_et_independant_de_l_ordre():
    b = base_synthetique()
    a = inc.draw_trips(b, 3)
    assert a.equals(inc.draw_trips(b.sample(fraction=1.0, shuffle=True, seed=1), 3))
    assert not a.equals(inc.draw_trips(b, 4))
    assert a.schema == b.schema
    cles = ["origin_edge", "destination_edge"]
    assert a.select(cles).unique().join(b.select(cles).unique(), on=cles, how="anti").height == 0
    assert set((a["depart_s"] // 3600).to_list()) <= {8, 9}


def test_tirage_effectifs_poisson():
    """Effectif d'une cellule (heure) : moyenne et variance égales à son effectif de base."""
    b = base_synthetique()
    n8 = b.filter(pl.col("depart_s") < 9 * 3600).height
    x = np.array(
        [inc.draw_trips(b, s).filter(pl.col("depart_s") < 9 * 3600).height for s in range(2000)]
    )
    assert x.mean() == pytest.approx(n8, abs=4 * (n8 / x.size) ** 0.5)
    assert x.var(ddof=1) == pytest.approx(n8, rel=0.15)


def plan(valeurs: np.ndarray) -> pl.DataFrame:
    d, s = valeurs.shape
    return pl.DataFrame(
        {
            "demand_seed": np.repeat(np.arange(d), s),
            "engine_seed": np.arange(d * s),
            "value": valeurs.ravel(),
        }
    )


def test_intervalle_calcul_a_la_main():
    r = inc.intervalle(plan(np.array([[1.0, 3.0], [5.0, 7.0], [9.0, 11.0]])))
    assert r["moyenne"] == 6.0
    assert r["ecart_type_moyennes_demande"] == 4.0
    assert r["t"] == pytest.approx(4.302653, abs=1e-6)  # Student 0,975 à 2 ddl
    assert r["demi_largeur"] == pytest.approx(4.302653 * 4 / 3**0.5, abs=1e-5)
    assert (r["carre_moyen_entre"], r["carre_moyen_intra"]) == (32.0, 2.0)
    assert (r["var_demande"], r["var_moteur"]) == (15.0, 2.0)
    assert r["part_demande"] == pytest.approx(15 / 17)


def test_intervalle_composante_negative_tronquee():
    r = inc.intervalle(plan(np.array([[0.0, 10.0], [0.0, 10.0]])))
    assert r["var_demande_brute"] == -25.0
    assert r["var_demande"] == 0.0


def test_couverture_et_composantes_sur_modele_connu():
    """5 x 10, sigma demande 2, sigma moteur 3 : couverture 95 %, composantes sans biais.

    L'intervalle naïf sur les 50 runs supposés indépendants couvre beaucoup moins.
    """
    rng = np.random.default_rng(12345)
    reps, couvre, naif, var_d, var_e = 3000, 0, 0, [], []
    for _ in range(reps):
        y = 100.0 + rng.normal(0, 2, (5, 1)) + rng.normal(0, 3, (5, 10))
        r = inc.intervalle(plan(y))
        couvre += r["ic95"][0] <= 100.0 <= r["ic95"][1]
        naif += abs(y.mean() - 100.0) <= 2.009575 * y.std(ddof=1) / 50**0.5
        var_d.append(r["var_demande_brute"])
        var_e.append(r["var_moteur"])
    assert 0.935 < couvre / reps < 0.965
    assert naif / reps < 0.80
    assert np.mean(var_d) == pytest.approx(4.0, rel=0.08)
    assert np.mean(var_e) == pytest.approx(9.0, rel=0.03)


def test_intervalle_refuse_plan_desequilibre_ou_double():
    df = plan(np.arange(6.0).reshape(3, 2))
    with pytest.raises(ValueError, match="équilibré"):
        inc.intervalle(df.head(5))
    with pytest.raises(ValueError, match="double"):
        inc.intervalle(pl.concat([df, df.head(1)]))
    with pytest.raises(ValueError, match="non finies"):
        inc.intervalle(df.with_columns(value=pl.lit(float("nan"))))


def test_run_refuse_trop_peu_de_graines_options_pilotees_et_sortie_non_vide(tmp_path):
    args = (tmp_path / "b.parquet", tmp_path / "cli", tmp_path / "o")
    with pytest.raises(ValueError, match="au moins"):
        inc.run(*args, [], n_demandes=4)
    with pytest.raises(ValueError, match="au moins"):
        inc.run(*args, [], n_graines=9)
    with pytest.raises(ValueError, match="pilotées"):
        inc.run(*args, ["--redraw"])
    (tmp_path / "o").mkdir()
    (tmp_path / "o" / "x").write_text("x")
    with pytest.raises(FileExistsError):
        inc.run(*args, [])


def petit_reseau(d: Path) -> tuple[list[str], pl.DataFrame]:
    """Grille 3 x 3 à double sens (200 m, 1 voie, 30 km/h), feu au centre, 2 heures de trajets."""
    noeuds = [(j * 3 + i, i * 200.0, j * 200.0) for j in range(3) for i in range(3)]
    aretes = []
    for n, x, y in noeuds:
        for m, x2, y2 in noeuds:
            if abs(x - x2) + abs(y - y2) == 200.0:
                aretes.append((len(aretes), n, m))
    pl.DataFrame(noeuds, schema=["node_id", "x", "y"], orient="row").write_parquet(d / "n.parquet")
    pl.DataFrame(aretes, schema=["edge_id", "u", "v"], orient="row").with_columns(
        length_m=pl.lit(200.0),
        lanes=pl.lit(1),
        maxspeed_kmh=pl.lit(30.0),
        highway=pl.lit("residential"),
    ).write_parquet(d / "e.parquet")
    pl.DataFrame({"node_id": [4]}).write_parquet(d / "i.parquet")
    rng = np.random.default_rng(7)
    o = rng.integers(0, len(aretes), 1500)
    trips = pl.DataFrame(
        {
            "origin_edge": o,
            "destination_edge": (o + rng.integers(1, len(aretes), 1500)) % len(aretes),
            "depart_s": (8 * 3600 + rng.integers(0, 3600, 1500)).astype(np.int32),
        }
    )
    args = [
        *("--network", str(d / "e.parquet"), "--nodes", str(d / "n.parquet")),
        *("--intersections", str(d / "i.parquet")),
        *("--params", str(FIXTURE), "--params-fixture-test", "--uturns-interdits"),
        *("--start-h", "8", "--hours", "1"),
    ]
    return args, trips


@pytest.mark.skipif(not ENGINE.exists(), reason="moteur release non construit")
def test_bout_en_bout_moteur_deterministe(tmp_path):
    args, trips = petit_reseau(tmp_path)
    base = tmp_path / "base.parquet"
    trips.write_parquet(base)
    a = inc.run(base, ENGINE, tmp_path / "a", args, log=lambda _: None)
    b = inc.run(base, ENGINE, tmp_path / "b", args, log=lambda _: None)
    assert a == b
    assert (tmp_path / "a" / "runs.csv").read_bytes() == (tmp_path / "b" / "runs.csv").read_bytes()
    runs = pl.read_csv(tmp_path / "a" / "runs.csv")
    assert runs.height == 50
    assert runs["engine_seed"].n_unique() == 50
    assert (runs["trajets"] == runs["arrives"] + runs["en_cours"]).all()
    r = a["metriques"]["temps_perdu_h"]
    assert (r["n_demande"], r["n_moteur"]) == (5, 10)
    assert r["var_demande"] > 0
    assert r["ic95"][0] < r["moyenne"] < r["ic95"][1]
