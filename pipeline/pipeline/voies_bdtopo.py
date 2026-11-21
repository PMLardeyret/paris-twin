"""V1.2c (b) : nombre de voies de la BD TOPO (IGN, tronçons de route, dép. 75) là où OSM n'en a pas.

Entrées : `data/processed/network_paris.parquet` (colonne `lanes_source` osm / default) et le
GeoJSON `data/raw/bdtopo/troncon_de_route_75_<date>.geojson` (voir `bdtopo_fetch`).
Sortie : `data/processed/network_paris_v12c.parquet` = le réseau d'origine + `source_voies`
(osm / bdtopo / defaut), `lanes_avant_v12c`, `bdtopo_cleabs`, `bdtopo_statut` ; `lanes` et
`storage_veh` sont mis à jour. network_paris.parquet n'est JAMAIS écrasé.

Appariement arête OSM -> tronçon BD TOPO (jamais forcé, tout doute marqué) :
- candidats : tronçons routiers (nature route, rond-point, bretelle, type autoroutier ; en service ;
  non fictifs) au même niveau (tunnel / pont / sol) ;
- recouvrement >= COUV_MIN de la longueur de l'arête (union des tampons de TAMPON_M des tronçons
  de même valeur de voies) ;
- cap : écart <= CAP_DEG entre l'arête et la partie du tronçon dans le tampon ; orienté si le
  tronçon est à sens unique (sens de numérisation selon `sens_de_circulation`), sinon sans orientation ;
- valeurs de voies divergentes (une autre valeur couvre plus de COUV_AUTRE_MAX) : `ambigu` (reste défaut) ;
- tronçon sans `nombre_de_voies` ou égal à 0 : `bd_sans_voies` (reste défaut).
Voies par sens (convention vérifiée sur les arêtes où OSM et BD TOPO existent, voir le rapport) :
sens unique BD TOPO -> nombre_de_voies ; double sens -> max(1, nombre_de_voies // 2) comme pour OSM.

Usage : uv run python -m pipeline.voies_bdtopo --date AAAA-MM-JJ
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import polars as pl
import shapely
from shapely.geometry import LineString
from shapely.strtree import STRtree

from pipeline.network import VEH_SPACING_M

ROOT = Path(__file__).resolve().parents[2]
PROC = ROOT / "data" / "processed"
TAMPON_M = 15.0  # même tampon que l'appariement capteurs (CLAUDE.md règle 3)
CAP_DEG = 20.0  # même cap que l'appariement capteurs
COUV_MIN = (
    0.8  # choix de travail : part de l'arête couverte par les tronçons de la valeur dominante
)
COUV_AUTRE_MAX = 0.2  # choix de travail : couverture maximale tolérée d'une autre valeur
NATURES = {
    "Route à 1 chaussée",
    "Route à 2 chaussées",
    "Bretelle",
    "Rond-point",
    "Type autoroutier",
}


def load_bdtopo(path: Path) -> pl.DataFrame:
    j = json.loads(path.read_text(encoding="utf-8"))
    rows = [
        {**f["properties"], "xy": json.dumps([c[:2] for c in f["geometry"]["coordinates"]])}
        for f in j["features"]
    ]
    d = pl.DataFrame(rows, infer_schema_length=None)
    return d.filter(
        pl.col("nature").is_in(sorted(NATURES))
        & (pl.col("etat_de_l_objet") == "En service")
        & ~pl.col("fictif")
    )


def niveau(position: str | None) -> int:
    """-1 tunnel, 0 sol, 1 pont (position_par_rapport_au_sol négative / nulle / positive)."""
    p = int(position) if position not in (None, "") else 0
    return -1 if p < 0 else 1 if p > 0 else 0


def voies_par_sens(n: int | None, sens: str | None) -> int | None:
    if n is None or n <= 0:
        return None
    if sens in ("Sens direct", "Sens inverse"):
        return int(n)
    return max(1, int(n) // 2)  # double sens ou sans objet : comme OSM (total // 2)


def azimut(line: LineString) -> float | None:
    """Cap (0-360) de la corde premier -> dernier point."""
    if line.is_empty or line.length == 0:
        return None
    (x0, y0), (x1, y1) = line.coords[0][:2], line.coords[-1][:2]
    return math.degrees(math.atan2(y1 - y0, x1 - x0)) % 360.0


def ecart_cap(a: float, b: float, oriente: bool) -> float:
    d = abs(a - b) % 360.0
    d = min(d, 360.0 - d)
    return d if oriente else min(d, 180.0 - d)


def apparier(edges: pl.DataFrame, bd: pl.DataFrame) -> pl.DataFrame:
    """Une ligne par arête de `edges` (edge_id, tunnel, bridge, geom_xy) : statut, voies, cleabs,
    couverture. Statuts : ok, aucun, ambigu, bd_sans_voies.

    Une arête OSM fusionnée peut couvrir plusieurs tronçons BD TOPO : la couverture est celle de
    l'union des tampons des tronçons retenus (même niveau, cap compatible, sens compatible si le
    tronçon est à sens unique) ; la valeur de voies dominante doit couvrir >= COUV_MIN de l'arête
    et aucune autre valeur plus de COUV_AUTRE_MAX, sinon `ambigu` (reste défaut)."""
    bgeo = [LineString(json.loads(s)) for s in bd["xy"].to_list()]
    tree = STRtree(bgeo)
    nature_niv = [niveau(p) for p in bd["position_par_rapport_au_sol"].to_list()]
    nvoies = bd["nombre_de_voies"].to_list()
    sens = bd["sens_de_circulation"].to_list()
    cle = bd["cleabs"].to_list()
    out = []
    for r in edges.iter_rows(named=True):
        g = LineString(json.loads(r["geom_xy"]))
        niv_e = -1 if r["tunnel"] else 1 if r["bridge"] else 0
        buf = g.buffer(TAMPON_M, cap_style="flat")
        ang_e = azimut(g)
        par_val: dict[int, list] = {}
        sans, ncand = [], 0
        for k in tree.query(buf):
            if nature_niv[k] != niv_e:
                continue
            zone = bgeo[k].buffer(TAMPON_M, cap_style="flat").intersection(g)
            if zone.length / g.length < 0.05:
                continue
            part = bgeo[k].intersection(buf)
            pieces = [x for x in getattr(part, "geoms", [part]) if x.geom_type == "LineString"]
            ang = [azimut(x) for x in pieces if x.length > 0]
            if ang_e is None or not ang:
                continue
            unique = sens[k] in ("Sens direct", "Sens inverse")
            if unique and sens[k] == "Sens inverse":
                ang = [(x + 180.0) % 360.0 for x in ang]
            if min(ecart_cap(ang_e, x, unique) for x in ang) > CAP_DEG:
                continue
            ncand += 1
            v = voies_par_sens(nvoies[k], sens[k])
            if v is None:
                sans.append((zone.length, cle[k]))
            else:
                par_val.setdefault(v, []).append((zone, cle[k]))
        if par_val:
            cov = {
                v: shapely.union_all([z for z, _ in lst]).length / g.length
                for v, lst in par_val.items()
            }
            dom = max(cov, key=lambda v: (cov[v], -v))
            autres = [c for v, c in cov.items() if v != dom]
            cles = ";".join(sorted({c for _, c in par_val[dom]}))
            if cov[dom] >= COUV_MIN and (not autres or max(autres) <= COUV_AUTRE_MAX):
                out.append(("ok", dom, cles, cov[dom], ncand))
            elif cov[dom] >= COUV_MIN or len(cov) > 1:
                out.append(("ambigu", None, cles, cov[dom], ncand))
            else:
                out.append(("aucun", None, None, cov[dom], ncand))
        elif sans:
            out.append(("bd_sans_voies", None, max(sans)[1], None, ncand))
        else:
            out.append(("aucun", None, None, None, ncand))
    return pl.DataFrame(
        out,
        schema={
            "bdtopo_statut": pl.Utf8, "bdtopo_voies": pl.Int64, "bdtopo_cleabs": pl.Utf8,
            "bdtopo_couverture": pl.Float64, "bdtopo_n_candidats": pl.Int64,
        },
        orient="row",
    ).with_columns(edges["edge_id"])  # fmt: skip


def enrichir(net: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """Applique : défaut + BD TOPO ok -> bdtopo ; sinon source inchangée (osm / defaut)."""
    d = net.join(m, on="edge_id", how="left", maintain_order="left")
    use = (pl.col("lanes_source") == "default") & (pl.col("bdtopo_statut") == "ok")
    d = d.with_columns(
        pl.col("lanes").alias("lanes_avant_v12c"),
        pl.when(use)
        .then(pl.lit("bdtopo"))
        .when(pl.col("lanes_source") == "osm")
        .then(pl.lit("osm"))
        .otherwise(pl.lit("defaut"))
        .alias("source_voies"),
        pl.when(use).then(pl.col("bdtopo_voies")).otherwise(pl.col("lanes")).alias("lanes"),
    )
    return d.with_columns(
        (pl.col("length_m") * pl.col("lanes") / VEH_SPACING_M).alias("storage_veh")
    )


CLASSES_BDTOPO = ("trunk", "primary", "secondary", "tertiary")  # DEC L1 : classes autorisées
CLASSES_REGLE = ("residential", "living_street")  # DEC L1 : 1 voie par sens
PLAFOND_OSM_PLUS = 1  # DEC L1 : BD TOPO jamais au-delà de OSM + 1 là où OSM a une valeur


def enrichir_l1(net: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """Règle L1 (PM, 2026-11-21), remplace `enrichir` pour la version v2 du réseau v12c.

    - valeur OSM présente : conservée (`osm`) ; la BD TOPO ne la modifie jamais, donc le plafond
      OSM + 1 est respecté par construction (diagnostic : `accord_osm`) ;
    - sans valeur OSM, residential / living_street : 1 voie par sens (`regle_1_voie`) ;
    - sans valeur OSM, trunk / primary / secondary / tertiary (hors `_link`) et appariement `ok` :
      BD TOPO (`bdtopo`) ;
    - sinon : défaut par classe (`defaut`).
    """
    d = net.join(m, on="edge_id", how="left", maintain_order="left")
    sans_osm = pl.col("lanes_source") == "default"
    regle = sans_osm & pl.col("highway").is_in(list(CLASSES_REGLE))
    bd = (
        sans_osm & pl.col("highway").is_in(list(CLASSES_BDTOPO)) & (pl.col("bdtopo_statut") == "ok")
    )
    d = d.with_columns(
        pl.col("lanes").alias("lanes_avant_v12c"),
        pl.when(pl.col("lanes_source") == "osm")
        .then(pl.lit("osm"))
        .when(regle)
        .then(pl.lit("regle_1_voie"))
        .when(bd)
        .then(pl.lit("bdtopo"))
        .otherwise(pl.lit("defaut"))
        .alias("source_voies"),
        pl.when(regle).then(pl.lit(1, pl.Int64))
        .when(bd).then(pl.col("bdtopo_voies"))
        .otherwise(pl.col("lanes"))
        .alias("lanes"),
    )  # fmt: skip
    return d.with_columns(
        (pl.col("length_m") * pl.col("lanes") / VEH_SPACING_M).alias("storage_veh")
    )


def enrichir_v3(net: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """Règle L1 révisée (PM, 2026-11-21) : la BD TOPO peut corriger OSM jusqu'à OSM + 1.

    Classes trunk / primary / secondary / tertiary, et `trunk_link` sans valeur OSM (règle trunk) :
    - valeur OSM présente, appariement `ok`, BD TOPO > OSM : lanes = min(BD, OSM + 1)
      (`osm_bdtopo`) ; BD TOPO <= OSM : OSM conservé (`osm`), jamais en dessous d'OSM ;
    - sans valeur OSM et appariement `ok` : BD TOPO (`bdtopo`) ;
    residential / living_street sans valeur OSM : 1 voie par sens (`regle_1_voie`) ; valeur OSM
    conservée ailleurs (autres classes, `trunk_link` avec valeur OSM : signalé dans le rapport) ;
    sinon défaut par classe (`defaut`).
    """
    d = net.join(m, on="edge_id", how="left", maintain_order="left")
    osm = pl.col("lanes_source") == "osm"
    ok = pl.col("bdtopo_statut") == "ok"
    cls = pl.col("highway").is_in(list(CLASSES_BDTOPO))
    cls_def = cls | (pl.col("highway") == "trunk_link")
    corr = osm & cls & ok & (pl.col("bdtopo_voies") > pl.col("lanes"))
    regle = ~osm & pl.col("highway").is_in(list(CLASSES_REGLE))
    bd = ~osm & cls_def & ok
    d = d.with_columns(
        pl.col("lanes").alias("lanes_avant_v12c"),
        pl.when(corr).then(pl.lit("osm_bdtopo"))
        .when(osm).then(pl.lit("osm"))
        .when(regle).then(pl.lit("regle_1_voie"))
        .when(bd).then(pl.lit("bdtopo"))
        .otherwise(pl.lit("defaut"))
        .alias("source_voies"),
        pl.when(corr).then(pl.min_horizontal(pl.col("bdtopo_voies"), pl.col("lanes") + PLAFOND_OSM_PLUS))
        .when(regle).then(pl.lit(1, pl.Int64))
        .when(bd).then(pl.col("bdtopo_voies"))
        .otherwise(pl.col("lanes"))
        .alias("lanes"),
    )  # fmt: skip
    return d.with_columns(
        (pl.col("length_m") * pl.col("lanes") / VEH_SPACING_M).alias("storage_veh")
    )


def accord_osm(net: pl.DataFrame, m: pl.DataFrame) -> pl.DataFrame:
    """Par classe : arêtes avec valeur OSM ET appariement BD TOPO `ok` ; accord, BD > OSM,
    BD > OSM + 1 (cas où le plafond L1 se serait appliqué), BD < OSM."""
    d = net.join(m, on="edge_id", how="inner").filter(
        (pl.col("lanes_source") == "osm") & (pl.col("bdtopo_statut") == "ok")
    )
    return (
        d.group_by("highway")
        .agg(
            pl.len().alias("n"),
            (pl.col("bdtopo_voies") == pl.col("lanes")).sum().alias("accord"),
            (pl.col("bdtopo_voies") > pl.col("lanes")).sum().alias("bd_sup"),
            (pl.col("bdtopo_voies") > pl.col("lanes") + PLAFOND_OSM_PLUS)
            .sum()
            .alias("bd_sup_plus1"),
            (pl.col("bdtopo_voies") < pl.col("lanes")).sum().alias("bd_inf"),
        )
        .sort("highway")
    )


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--bdtopo", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=PROC / "network_paris_v12c.parquet")
    ap.add_argument("--regle", choices=["v1", "l1", "v3"], default="v1")
    ap.add_argument("--reuse-appariement", action="store_true")
    a = ap.parse_args(argv)
    if a.regle in ("l1", "v3"):
        if a.out == PROC / "network_paris_v12c.parquet" or (
            a.out.exists() and a.out.name == "network_paris_v12c_v2.parquet"
        ):
            raise SystemExit("regle l1 : donner --out avec un nouveau nom (v1 conservée)")
        net = pl.read_parquet(PROC / "network_paris.parquet")
        m = pl.read_parquet(PROC / "bdtopo_appariement_v12c.parquet")
        out = (enrichir_l1 if a.regle == "l1" else enrichir_v3)(net, m)
        out.write_parquet(a.out)
        print(out["source_voies"].value_counts())
        print(accord_osm(net, m))
        return
    bd = load_bdtopo(
        a.bdtopo or ROOT / "data" / "raw" / "bdtopo" / f"troncon_de_route_75_{a.date}.geojson"
    )
    net = pl.read_parquet(PROC / "network_paris.parquet")
    m = apparier(net, bd)  # toutes les arêtes (les arêtes OSM servent à valider la convention)
    m.write_parquet(PROC / "bdtopo_appariement_v12c.parquet")
    out = enrichir(net, m)
    out.write_parquet(a.out)
    print(out["source_voies"].value_counts())
    print(m["bdtopo_statut"].value_counts())


if __name__ == "__main__":
    main()
