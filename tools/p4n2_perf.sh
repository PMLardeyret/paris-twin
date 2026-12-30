#!/bin/bash
# P4-nuit-2 (ADR-011, étape 2 ; fiche EXP-022) : performance du secteur à frontière figée, demande
# avec couches, 1 à 20 cœurs. HORS GO v2 : entrées de tools/p4n2_entrees.py (aucune entrée gelée).
# Usage : tools/p4n2_perf.sh <mesure> ; mesures : smoke, m1, m2, m3 <N...>, m4. Sorties : results/perf/p4n2/.
set -u
W=/home/pm/projets/paris-twin/.usine/nuit
PAR=/home/pm/projets/paris-twin/data/processed
cd "$W" || exit 1
O=results/perf/p4n2
mkdir -p "$O"
CLI=engine/target/release/cli
ARGS=(--network "$PAR/network_paris_v12c_v2.parquet"
  --nodes data/processed/p4n2_base/network_nodes.parquet
  --intersections data/processed/p4n2/intersections_v12c.parquet
  --uturns "$PAR/uturns_osm.parquet"
  --trips demand/provisional_couches_p4n2_s20261229.parquet
  --sector-edges data/processed/p4n2/secteur_p4n2_simule.parquet
  --border-flows "$PAR/bordure_magenta_v2.parquet"
  --signal-plans "$PAR/feux_secteur_refA_v2.parquet"
  --params data/processed/p4n2/params_p4n2.json
  --start-h 6 --hours 14 --drain-h 1)

# run <nom> <fils> <graines> [options...] : un processus, journal et temps dans $O/<nom>/
run () {
  local n=$1 t=$2 s=$3; shift 3
  local d=$O/$n
  mkdir -p "$d"
  echo "debut $(date -Is) charge $(cut -d' ' -f1-3 /proc/loadavg) fils=$t graines=$s $*" > "$d/meta.txt"
  RAYON_NUM_THREADS=$t timeout 900 /usr/bin/time -v "$CLI" "${ARGS[@]}" --seeds "$s" "$@" \
    --summary "$d/summary.json" --out "$d/edges_hourly.parquet" > "$d/run.log" 2>&1
  echo "rc=$? fin $(date -Is)" >> "$d/meta.txt"
}
seeds () { seq -s, 1 "$1"; }

case "${1:-}" in
  smoke) run smoke 20 1 ;;
  m1) for rep in 1 2; do for t in 1 2 4 8 12 16 20; do run "m1_t${t}_r${rep}" "$t" 1; done; done ;;
  m2) for n in 1 2 4 8 12 16 20; do run "m2_n${n}" "$n" "$(seeds "$n")"; done ;;
  m3) shift; for n in "$@"; do
        for i in $(seq 1 "$n"); do run "m3_n${n}_p${i}" 1 "$i" & done; wait
      done ;;
  m4) run m4_static 20 1 --static-assign --bpr-alpha 0.15 --bpr-beta 4.0 ;;
  *) echo "mesure inconnue"; exit 2 ;;
esac
