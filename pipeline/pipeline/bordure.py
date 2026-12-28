"""S2 (PROGRAMME 2.2, audit R1) : secteur Magenta à frontière figée, flux de bordure observés.

Usage (depuis pipeline/) :
    uv run python -m pipeline.bordure [--force]

Produit, sans rien écraser (refus si une sortie existe, sauf --force) :
- `docs/reports/S2_secteur_aretes_v2.csv` (versionné) : arêtes du sous-réseau simulé avec leur rôle ;
- `data/processed/secteur_magenta_simule_v1.parquet` (edge_id, role) : `--sector-edges` du moteur ;
- `data/processed/secteur_magenta_score_v1.parquet` (edge_id) : arêtes du secteur noté (règle des
  milieux de la fiche ADR-003 v3, 530 arêtes), format `--secteur-aretes` de `calib_report` ;
- `data/processed/bordure_magenta_v2.parquet` : flux observés des entrées (`--border-flows`) ;
- `data/processed/bordure_magenta_v2_stats.json` : provenance, empreintes, effectifs.
v2 (refus S2_validation_v1, règle PM du DEC-log) : série posée sur l'arc du représentant seul ; plus
de colonne `borne_k` (borne de capacité dans le moteur ; k = sensibilité, valeur dans les stats).

Définitions (DEC-log, 28 déc., sim-engineer) :
- fenêtre de la fiche ADR-003 v3 (L93 [652 500 ; 654 000[ x [6 862 750 ; 6 864 250[) ;
- sous-réseau simulé = arêtes dont au moins une extrémité de géométrie est dans la fenêtre ;
- rôles TOPOLOGIQUES sur ce sous-réseau (P1-N1 : re-mesure) : entrée = un prédécesseur hors du
  sous-réseau, sortie = un successeur hors du sous-réseau ; le moteur les recalcule et refuse un
  fichier dont la colonne `role` diffère ;
- entrée observée : arc d'une station de BORDURE (pli de bordure de `splits_guard.score_scope`,
  K3 comprises), une seule par série (groupe K3), sur un arc du REPRÉSENTANT seulement (ADR-002) :
  si aucun arc du représentant n'est une entrée, l'entrée reste a priori ; si plusieurs, celle
  d'où part la plus longue chaîne d'arcs du représentant (branche principale), puis la plus en
  amont. Série = celle du représentant,
  moyenne par heure locale sur les jours de CALAGE (`splits_guard.calage_scope`), lignes `usable` ;
- borne : capacité physique de l'arête, appliquée par le moteur ; k (facteur global de la
  demande, `scale_factor`) n'est qu'une sensibilité (`--border-k`), consignée dans les stats.
Aucune station de calage, tenue ou hors score n'alimente la bordure : refus explicite sinon.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from pipeline import sectors, splits_guard

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
NETWORK = PROC / "network_paris_v12c_v3.parquet"
SENSORS = PROC / "sensor_edges_v4.parquet"
COUNTS = PROC / "counts.parquet"
DEMAND_STATS = PROC / "demand_provisional_stats.json"
OUT_CSV = ROOT / "docs" / "reports" / "S2_secteur_aretes_v3.csv"
OUT_SIM = PROC / "secteur_magenta_simule_v1.parquet"
OUT_SCORE = PROC / "secteur_magenta_score_v1.parquet"
OUT_BORD = PROC / "bordure_magenta_v3.parquet"  # v3 : capteurs v4 (K3_court), demande v4
OUT_STATS = PROC / "bordure_magenta_v3_stats.json"

# Fiche ADR-003 v3 (docs/reports/ADR003_fiche_secteur_v3.md), fenêtre de 1 500 m (ADR-001).
X0, Y0, W = 652500.0, 6862750.0, 1500.0


def _sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _inwin(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return (x >= X0) & (x < X0 + W) & (y >= Y0) & (y < Y0 + W)


def roles(edges: pl.DataFrame, garde: set[int]) -> dict[int, str]:
    """Rôle topologique de chaque arête gardée (colonnes edge_id, u, v du réseau complet)."""
    ids = edges["edge_id"].to_list()
    u = dict(zip(ids, edges["u"].to_list()))
    v = dict(zip(ids, edges["v"].to_list()))
    entrant: dict[int, list[int]] = {}
    sortant: dict[int, list[int]] = {}
    for e in ids:
        entrant.setdefault(v[e], []).append(e)
        sortant.setdefault(u[e], []).append(e)
    out = {}
    for e in sorted(garde):
        ent = any(p not in garde for p in entrant.get(u[e], []))
        sor = any(s not in garde for s in sortant.get(v[e], []))
        out[e] = {
            (True, True): "entree_sortie",
            (True, False): "entree",
            (False, True): "sortie",
            (False, False): "interieur",
        }[(ent, sor)]
    return out


def aretes_secteur(net: pl.DataFrame) -> pl.DataFrame:
    """Arêtes du sous-réseau simulé : edge_id, role, milieu_dans_fenetre, highway, name."""
    g = [np.asarray(json.loads(s), dtype=float) for s in net["geom_xy"].to_list()]
    u_in = _inwin(np.array([a[0, 0] for a in g]), np.array([a[0, 1] for a in g]))
    v_in = _inwin(np.array([a[-1, 0] for a in g]), np.array([a[-1, 1] for a in g]))
    mx, my = sectors.edge_midpoints(net)
    m_in = _inwin(mx, my)
    ids = np.asarray(net["edge_id"].to_list())
    garde = {int(e) for e in ids[u_in | v_in]}
    if not set(ids[m_in].tolist()) <= garde:
        raise ValueError("une arête du secteur noté (milieu dans la fenêtre) n'est pas simulée")
    r = roles(net.select("edge_id", "u", "v"), garde)
    milieu = dict(zip(ids.tolist(), m_in.tolist()))
    d = net.filter(pl.col("edge_id").is_in(sorted(garde))).select("edge_id", "highway", "name")
    return (
        d.with_columns(
            role=pl.col("edge_id").replace_strict(r, return_dtype=pl.Utf8),
            milieu_dans_fenetre=pl.col("edge_id").replace_strict(milieu, return_dtype=pl.Boolean),
        )
        .select("edge_id", "role", "milieu_dans_fenetre", "highway", "name")
        .sort("edge_id")
    )


def entrees_observees(se: pl.DataFrame, sect: pl.DataFrame, bordure: set[int], net: pl.DataFrame):
    """Une entrée observée par série de bordure : edge_id, iu_ac (série), iu_ac_arc, arc_source.

    `se` : lignes capteur-arête (`sensor_edges_v3`). Refus si une station de la série n'est pas
    de bordure, si une série n'a pas de représentant de bordure, ou si deux séries tombent sur la
    même arête (jamais de somme par arc).
    """
    ent = set(sect.filter(pl.col("role").str.starts_with("entree"))["edge_id"].to_list())
    rows = se.filter(
        pl.col("iu_ac").is_in(sorted(bordure))
        & (pl.col("kind") == "permanent")
        # usable, ou exclue par K3 seule (doublon usable avant dédoublonnage, `usable_v1`)
        & (pl.col("usable") | (pl.col("k3_exclu") & pl.col("usable_v1")))
        & pl.col("edge_id").is_not_null()
    ).with_columns(groupe=pl.coalesce("k3_groupe", "iu_ac"))
    u = dict(zip(net["edge_id"].to_list(), net["u"].to_list()))
    v = dict(zip(net["edge_id"].to_list(), net["v"].to_list()))
    out = []
    for (gk,), grp in rows.group_by(["groupe"], maintain_order=True):
        rep = grp.filter(
            pl.col("usable") & (pl.col("k3_role").is_null() | (pl.col("k3_role") == "representant"))
        )
        reps = set(rep["iu_ac"].to_list())
        if len(reps) != 1:
            raise ValueError(f"série de bordure {gk} : {len(reps)} représentant(s) usable")
        serie = reps.pop()
        if serie not in bordure:
            raise ValueError(f"série {gk} : représentant hors bordure")
        # ADR-002 : la série n'est posée que sur les arcs du représentant.
        src, sub = "representant", rep
        arcs = set(rep["edge_id"].to_list())
        cand = sorted(arcs & ent)
        if not cand:
            continue
        n_cand = len(cand)
        # la plus en amont : on retire une candidate atteignable depuis une autre par les arcs
        # de la série (successeurs de proche en proche).
        succ = {e: [f for f in arcs if u[f] == v[e]] for e in arcs}

        def aval(a: int, succ: dict[int, list[int]] = succ) -> set[int]:
            vu, pile = {a}, [a]
            while pile:
                for y in succ[pile.pop()]:
                    if y not in vu:
                        vu.add(y)
                        pile.append(y)
            return vu

        # 1) entrée d'où part la plus longue chaîne d'arcs de la série (branche principale, pas
        #    un arc parallèle isolé) ; 2) la plus en amont parmi elles.
        long_max = max(len(aval(c)) for c in cand)
        cand = [c for c in cand if len(aval(c)) == long_max]
        amont = [c for c in cand if not any(c in aval(o) for o in cand if o != c)]
        if len(amont) != 1:
            raise ValueError(f"série {gk} : {len(amont)} entrées les plus en amont ({amont})")
        e = amont[0]
        arc_st = sub.filter(pl.col("edge_id") == e)["iu_ac"].min()
        out.append(
            {
                "edge_id": int(e),
                "iu_ac": int(serie),
                "iu_ac_arc": int(arc_st),
                "arc_source": src,
                "entrees_candidates": n_cand,
            }
        )
    d = pl.DataFrame(
        out,
        schema={
            "edge_id": pl.Int64,
            "iu_ac": pl.Int64,
            "iu_ac_arc": pl.Int64,
            "arc_source": pl.Utf8,
            "entrees_candidates": pl.Int64,
        },
    )
    if d["edge_id"].n_unique() != d.height:
        raise ValueError("deux séries de bordure sur la même arête d'entrée (somme interdite)")
    return d.sort("edge_id")


def serie_bordure(counts_path: Path, stations: list[int], days: list) -> pl.DataFrame:
    """Débit moyen par (station, heure locale de début) sur `days`, lignes usable ; n = jours."""
    return (
        pl.scan_parquet(counts_path)
        .filter(
            pl.col("usable")
            & pl.col("q").is_not_null()
            & pl.col("iu_ac").cast(pl.Int64).is_in(sorted(stations))
            & pl.col("t_start_local").dt.date().is_in(sorted(days))
        )
        .with_columns(iu_ac=pl.col("iu_ac").cast(pl.Int64), hour=pl.col("t_start_local").dt.hour())
        .group_by("iu_ac", "hour")
        .agg(q=pl.col("q").cast(pl.Float64).mean(), n=pl.col("q").len())
        .sort("iu_ac", "hour")
        .collect()
    )


def build(
    proc: Path = PROC,
    out_csv: Path = OUT_CSV,
    out_sim: Path = OUT_SIM,
    out_score: Path = OUT_SCORE,
    out_bord: Path = OUT_BORD,
    out_stats: Path = OUT_STATS,
    demand_stats: Path = DEMAND_STATS,
    force: bool = False,
    log=print,
) -> dict:
    sorties = (out_csv, out_sim, out_score, out_bord, out_stats)
    # arêtes simulées et notées : géométrie seule ; un fichier existant n'est gardé que s'il est
    # identique octet pour octet à celui qu'on écrirait (contrôlé plus bas), sinon refus
    garder = {p for p in (out_sim, out_score) if p.exists()}
    if not force and any(p.exists() for p in sorties if p not in garder):
        raise SystemExit(f"refus : sortie existante ({[str(p) for p in sorties if p.exists()]})")
    sc = splits_guard.calage_scope()
    score = splits_guard.score_scope()
    if sc is None or score is None:
        raise SystemExit("fichier de splits absent : bordure non constructible sans split, refus")
    jours = sorted(sc[0])
    dstats = json.loads(Path(demand_stats).read_text(encoding="utf-8"))
    splits_guard.check_artifact(dstats)
    k = float(dstats["scale_factor"])
    if not (np.isfinite(k) and k > 1.0):
        raise ValueError(f"borne k = facteur de la demande invalide ({k})")

    net = pl.read_parquet(proc / NETWORK.name)
    sect = aretes_secteur(net)
    se = pl.read_parquet(proc / SENSORS.name)
    obs = entrees_observees(se, sect, score["bordure"], net)
    stations = sorted(set(obs["iu_ac"].to_list()))
    interdites = set(stations) & (score["calage"] | score["tenues"] | score["hors_score"])
    if interdites or not set(stations) <= score["bordure"]:
        raise ValueError(f"{len(interdites)} station(s) non de bordure dans la bordure : refus")
    s = serie_bordure(proc / COUNTS.name, stations, jours)
    bord = (
        obs.join(s, on="iu_ac", how="inner")
        .rename({"q": "q_obs_vph", "n": "n_jours"})
        .with_columns(
            hour=pl.col("hour").cast(pl.Int64),
            n_jours=pl.col("n_jours").cast(pl.Int64),
        )
        .select("edge_id", "hour", "q_obs_vph", "n_jours", "iu_ac", "iu_ac_arc", "arc_source")
        .sort("edge_id", "hour")
    )
    sect = sect.with_columns(
        observee=pl.col("edge_id").is_in(obs["edge_id"].to_list()),
    ).join(obs.select("edge_id", pl.col("iu_ac").alias("iu_ac_serie")), on="edge_id", how="left")

    for p in sorties:
        p.parent.mkdir(parents=True, exist_ok=True)
    sect.write_csv(out_csv)
    for p, t in (
        (out_sim, sect.select("edge_id", "role")),
        (out_score, sect.filter("milieu_dans_fenetre").select("edge_id")),
    ):
        if p in garder and not force:
            tmp = p.with_name(p.stem + ".tmp.parquet")
            t.write_parquet(tmp)
            same = _sha256(tmp) == _sha256(p)
            tmp.unlink()
            if not same:
                raise SystemExit(f"refus : {p.name} changerait (nouveau nom ou --force)")
        else:
            t.write_parquet(p)
    bord.write_parquet(out_bord)

    n_role = sect.group_by("role").len().sort("role")
    stats = {
        "tache": "S2 (PROGRAMME 2.2) : bordure observee du secteur Magenta",
        **splits_guard.provenance(),
        "jours_calage": len(jours),
        "fenetre_l93": [X0, Y0, W],
        "aretes_simulees": sect.height,
        "aretes_score": int(sect["milieu_dans_fenetre"].sum()),
        "roles": dict(zip(n_role["role"].to_list(), n_role["len"].to_list())),
        "entrees_observees": obs.height,
        "entrees_a_priori": int(sect["role"].str.starts_with("entree").sum()) - obs.height,
        "stations_bordure_utilisees": len(stations),
        "stations_bordure_du_split": len(score["bordure"]),
        "heures_par_entree": {
            str(e): int(n) for e, n in bord.group_by("edge_id").len().sort("edge_id").iter_rows()
        },
        "n_jours_min": int(bord["n_jours"].min()),
        "borne": "capacite physique de l'arete (moteur : saturation x voies x facteur, params.toml)",
        "borne_k_sensibilite": k,
        "borne_k_source": "scale_factor de demand_provisional_stats.json (facteur global de la "
        "demande a priori) ; SENSIBILITE seulement (--border-k), pas la regle (DEC-log, PM)",
        "demande_stats_sha256": _sha256(demand_stats),
        "sha256_entrees": {n: _sha256(proc / n) for n in (NETWORK.name, SENSORS.name, COUNTS.name)}
        | {
            "splits_guard.py": _sha256(Path(splits_guard.__file__)),
            "bordure.py": _sha256(Path(__file__)),
        },
        "sha256_sorties": {p.name: _sha256(p) for p in (out_csv, out_sim, out_score, out_bord)},
    }
    out_stats.write_text(json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    log(json.dumps(stats, ensure_ascii=False, indent=1))
    return stats


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    build(force=a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
