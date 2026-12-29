#!/bin/bash
# S7 (ADR-010 p.32), HORS protocole GO v2 : runs contrefactuels de la piste capacité.
# Même commande que results/sim/S2_go/cmd_run_go.sh (secteur, bordure_magenta_v2, à vide, 10 graines),
# demande actuelle demand/provisional.parquet (pas la v2). Seule l'entrée de la piste change.
# Entrées : tools/s7_capacite.py prepare --out-dir results/sim/S7_inputs. Sorties : results/sim/S7_*.
set -u
cd /home/pm/projets/paris-twin
P=data/processed
I=results/sim/S7_inputs
run () { # dossier, réseau, plans, params
  d=results/sim/$1
  mkdir -p "$d"
  echo "=== $d $(date -Is) net=$2 plans=$3 params=$4"
  /usr/bin/time -v engine/target/release/cli --network "$2" \
    --nodes $P/network_nodes.parquet --intersections $P/intersections_v12c.parquet \
    --trips demand/provisional.parquet \
    --sector-edges $P/secteur_magenta_simule_v1.parquet \
    --border-flows $P/bordure_magenta_v2.parquet \
    --start-h 6 --hours 14 --drain-h 1 --seeds 1,2,3,4,5,6,7,8,9,10 \
    --signal-plans "$3" --params "$4" \
    --summary "$d/summary.json" --out "$d/edges_hourly.parquet" > "$d/run.log" 2>&1
  echo "rc=$? $(date -Is)"; grep -E "Elapsed|Maximum resident" "$d/run.log"
}
N=$P/network_paris_v12c_v3.parquet
V1=$P/feux_secteur_refA_v1.parquet
V3=$P/feux_secteur_refA_v3.parquet
PJ=$P/params.json
run S7_base   $N               $V1 $PJ
run S7_a_bas  $I/network_a_bas.parquet  $V1 $PJ
run S7_a_haut $I/network_a_haut.parquet $V1 $PJ
run S7_a_osm  $I/network_a_osm.parquet  $V1 $PJ
run S7_b_s1000 $N $V1 $I/params_b_s1000.json
run S7_b_s800  $N $V1 $I/params_b_s800.json
run S7_b_s1200 $N $V1 $I/params_b_s1200.json
run S7_c_v3    $N $V3 $PJ
run S7_abc     $I/network_a_haut.parquet $V3 $I/params_b_s1000.json
run S7_abc_s800 $I/network_a_haut.parquet $V3 $I/params_b_s800.json
echo FIN
