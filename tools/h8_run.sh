#!/usr/bin/env bash
# H8 (decision PM I3) : avant / apres la regle des demi-tours. Depart a 5 h (standard I2),
# fenetre 5-9 h + 1 h de vidange, graines 1, 2, 3, 5 reaffectations, p_guided 0,5 (defaut CLI).
# Demande : demand/provisional.parquet (contaminee, provisoire). A lancer depuis la racine du depot.
# Usage : bash tools/h8_run.sh VARIANTE   (VARIANTE = permis | osm | interdits)
# K1 : la fixture de parametres n'est admise qu'avec --params-fixture-test (run etiquete
# « parametres de fixture » dans la provenance).
set -euo pipefail
v="${1:?variante : permis | osm | interdits}"
case "$v" in
  permis) flag=(--uturns-legacy) ;;
  osm) flag=(--uturns data/processed/uturns_osm.parquet) ;;
  interdits) flag=(--uturns-interdits) ;;
  *) echo "variante inconnue : $v" >&2; exit 2 ;;
esac
out="results/sim/H8_demitours/$v"
mkdir -p "$out"
engine/target/release/cli.exe \
  --network data/processed/network_paris.parquet \
  --nodes data/processed/network_nodes.parquet \
  --intersections data/processed/intersections.parquet \
  --params engine/core/tests/data/params_v1.json --params-fixture-test \
  --trips demand/provisional.parquet \
  --start-h 5 --hours 4 --drain-h 1 --seeds 1,2,3 \
  --assign --max-iterations 5 \
  --summary "$out/summary.json" --ring-log "$out/rings.csv" \
  --out "$out/edges_hourly.parquet" "${flag[@]}" > "$out/log.txt" 2>&1
echo "$v termine : $out"
