#!/bin/bash
# P4-nuit-4 (ADR-011, etape 4 ; fiche EXP-024) : blocage de Paris en dynamique, essai controle.
# HORS GO v2 : entrees de tools/p4n2_entrees.py (aucune entree gelee) ; demandes derivees de
# tools/p4n4_demandes.py (scratchpad, diagnostic). Paris entier, routage a vide, 6-10 h + 0,5 h.
# Usage : tools/p4n4_blocage.sh <nom> <ref|new> <base|sans_bois|alea_meme_n> <graine> [options...]
set -u
W=/home/pm/projets/paris-twin/.usine/nuit
PAR=/home/pm/projets/paris-twin/data/processed
DEM=${P4N4_DEM:-/tmp/claude-1000/s/207771993470/scratchpad/p4n4/demandes}
cd "$W" || exit 1
n=$1 bin=$2 dem=$3 s=$4; shift 4
case "$bin" in
  ref) CLI=engine/target/p4n4_ref/engine/target/release/cli ;;
  new) CLI=engine/target/release/cli ;;
  *) echo "binaire inconnu"; exit 2 ;;
esac
case "$dem" in
  base) T=demand/provisional_couches_p4n2_s20261229.parquet ;;
  *) T=$DEM/$dem.parquet ;;
esac
d=results/p4n4/$n
mkdir -p "$d"
ARGS=(--network "$PAR/network_paris_v12c_v2.parquet"
  --nodes data/processed/p4n2_base/network_nodes.parquet
  --intersections data/processed/p4n2/intersections_v12c.parquet
  --uturns "$PAR/uturns_osm.parquet"
  --trips "$T" --params data/processed/p4n2/params_p4n2.json
  --start-h 6 --hours 4 --drain-h 0.5 --seeds "$s"
  --ring-log "$d/rings.csv" --summary "$d/summary.json" --out "$d/edges_hourly.parquet" "$@")
echo "$CLI ${ARGS[*]}" > "$d/cmd.txt"
echo "debut $(date -Is) charge $(cut -d' ' -f1-3 /proc/loadavg) sha_cli $(sha256sum "$CLI" | cut -c1-16)" > "$d/meta.txt"
RAYON_NUM_THREADS=20 timeout 900 /usr/bin/time -v "$CLI" "${ARGS[@]}" > "$d/run.log" 2>&1
echo "rc=$? fin $(date -Is)" >> "$d/meta.txt"
