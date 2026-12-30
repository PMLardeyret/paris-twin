//! Mode secteur seul (frontiere figee approchee) et lecture d'une liste de trajets (V1.7).

use arrow::array::{ArrayRef, Int32Array, Int64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use std::fs::File;
use std::sync::Arc;
use twin_core::demand::{read_trips, synthetic_trips, Trip};
use twin_core::error::EngineError;
use twin_core::network::{EdgeConsts, Network};
use twin_core::output::{parquet_bytes, write_parquet};
use twin_core::params::Params;
use twin_core::routing::{cut_to_sector, routing_costs, shortest_routes};
use twin_core::signals::SignalTable;
use twin_core::sim::{run_one, Scenario, SimConfig};

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

const PEAK: SimConfig = SimConfig {
    start_s: 8.0 * 3600.0,
    end_s: 9.0 * 3600.0,
    max_drain_s: 3600.0,
    no_block_box: false,
    node_rules: twin_core::sim::NodeRules::OFF,
};

#[test]
fn decoupe_en_troncons_avec_heure_d_entree_a_vide() {
    // Couloir 0 -> 5, secteur = aretes 1, 2 et 4 : deux troncons (1..2) et (4..4).
    let net = Network::corridor(&[(100.0, 1, 36.0, 1.0); 5]).unwrap();
    let cost = vec![10.0, 20.0, 30.0, 40.0, 50.0];
    let trips = [Trip {
        origin: 0,
        dest: 4,
        depart_s: 100.0,
    }];
    let routes = shortest_routes(&net, &trips, &cost);
    let keep = [false, true, true, false, true];
    let cut = cut_to_sector(&trips, &routes, &cost, &keep);
    assert_eq!(
        cut,
        vec![
            Trip {
                origin: 1,
                dest: 2,
                depart_s: 110.0
            },
            Trip {
                origin: 4,
                dest: 4,
                depart_s: 200.0
            },
        ]
    );
    // Trajet hors secteur : aucun troncon.
    let none = cut_to_sector(&trips, &routes, &cost, &[false; 5]);
    assert!(none.is_empty());
}

#[test]
fn sous_reseau_conserve_les_temps_des_plans() {
    let p = params();
    let net = Network::grid(4, 4, 200.0, 1, 50.0, "secondary", true).unwrap();
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    // On garde les aretes dont les deux extremites ont x <= 400 m (3 colonnes sur 4).
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| net.node_xy[e.from].0 <= 400.0 && net.node_xy[e.to].0 <= 400.0)
        .collect();
    let (sub, emap, nmap) = net.subnetwork(&keep).unwrap();
    assert_eq!(sub.edges.len(), keep.iter().filter(|k| **k).count());
    assert_eq!(sub.node_ids.len(), 12);
    let ssig = sig.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    for (e, m) in emap.iter().enumerate() {
        let Some(se) = *m else { continue };
        assert_eq!(sub.edges[se].id, net.edges[e].id);
        match (sig.edge_signal[e], ssig.edge_signal[se]) {
            (None, None) => {}
            (Some((pi, k)), Some((spi, sk))) => {
                let (a, b) = (&sig.plans[pi as usize], &ssig.plans[spi as usize]);
                assert_eq!(k, sk);
                assert_eq!(a.cycle_s.to_bits(), b.cycle_s.to_bits());
                assert_eq!(a.offset_s.to_bits(), b.offset_s.to_bits());
                assert_eq!(
                    a.phases[k as usize].eff_start_s.to_bits(),
                    b.phases[k as usize].eff_start_s.to_bits()
                );
                assert_eq!(
                    a.phases[k as usize].eff_end_s.to_bits(),
                    b.phases[k as usize].eff_end_s.to_bits()
                );
                assert_eq!(sub.edges[se].to, nmap[a.node].unwrap());
                assert_eq!(b.node, nmap[a.node].unwrap());
            }
            _ => panic!("rattachement de feu perdu pour l'arete {e}"),
        }
    }
}

#[test]
fn secteur_egal_au_reseau_reproduit_paris_bit_a_bit() {
    // Secteur = toutes les aretes : decoupe identite, plans identiques, sorties identiques.
    let p = params();
    let net = Network::grid(6, 6, 200.0, 1, 50.0, "secondary", true).unwrap();
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let consts = EdgeConsts::new(&net, &p);
    let cost = routing_costs(&net, &consts, &sig);
    let trips = synthetic_trips(&net, 3000, PEAK.start_s, PEAK.end_s, &[], 7);
    let routes = shortest_routes(&net, &trips, &cost);
    let keep = vec![true; net.edges.len()];
    let cut = cut_to_sector(&trips, &routes, &cost, &keep);
    assert_eq!(cut, trips);
    let (sub, emap, nmap) = net.subnetwork(&keep).unwrap();
    let ssig = sig.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let scost = routing_costs(&sub, &EdgeConsts::new(&sub, &p), &ssig);
    let sroutes = shortest_routes(&sub, &cut, &scost);
    let a = run_one(
        Scenario {
            net: &net,
            params: &p,
            signals: &sig,
            trips: &trips,
            routes: &routes,
        },
        PEAK,
        3,
    )
    .unwrap();
    let b = run_one(
        Scenario {
            net: &sub,
            params: &p,
            signals: &ssig,
            trips: &cut,
            routes: &sroutes,
        },
        PEAK,
        3,
    )
    .unwrap();
    assert_eq!(
        parquet_bytes(&net, &consts, &[a]).unwrap(),
        parquet_bytes(&sub, &EdgeConsts::new(&sub, &p), &[b]).unwrap()
    );
}

#[test]
fn secteur_partiel_conserve_les_vehicules() {
    let p = params();
    let net = Network::grid(6, 6, 200.0, 1, 50.0, "secondary", true).unwrap();
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let cost = routing_costs(&net, &EdgeConsts::new(&net, &p), &sig);
    let trips = synthetic_trips(&net, 3000, PEAK.start_s, PEAK.end_s, &[], 11);
    let routes = shortest_routes(&net, &trips, &cost);
    let keep: Vec<bool> = net
        .edges
        .iter()
        .map(|e| net.node_xy[e.from].1 <= 600.0 && net.node_xy[e.to].1 <= 600.0)
        .collect();
    let (sub, emap, nmap) = net.subnetwork(&keep).unwrap();
    let ssig = sig.restrict(&emap, &nmap, sub.edges.len()).unwrap();
    let cut: Vec<Trip> = cut_to_sector(&trips, &routes, &cost, &keep)
        .into_iter()
        .map(|t| Trip {
            origin: emap[t.origin].unwrap(),
            dest: emap[t.dest].unwrap(),
            depart_s: t.depart_s,
        })
        .collect();
    assert!(!cut.is_empty() && cut.len() < 2 * trips.len());
    let scost = routing_costs(&sub, &EdgeConsts::new(&sub, &p), &ssig);
    let sroutes = shortest_routes(&sub, &cut, &scost);
    assert!(sroutes.trip_route.iter().all(Option::is_some));
    let last = cut.iter().map(|t| t.depart_s).fold(PEAK.end_s, f64::max);
    let cfg = SimConfig {
        end_s: last.floor() + 1.0,
        ..PEAK
    };
    let o = run_one(
        Scenario {
            net: &sub,
            params: &p,
            signals: &ssig,
            trips: &cut,
            routes: &sroutes,
        },
        cfg,
        1,
    )
    .unwrap();
    let released = cut
        .iter()
        .filter(|t| t.depart_s >= cfg.start_s && t.depart_s < cfg.end_s)
        .count() as u64;
    assert_eq!(o.departed, released);
    assert_eq!(o.departed, o.arrived + o.en_cours);
}

/// Fichier de trajets au format V1.6 v2 : `origin` / `destination` = node_id (leurre, jamais
/// lus), `origin_edge` / `destination_edge` = edge_id, `depart_s`.
fn trips_file(name: &str, cols: Vec<(&str, Vec<i64>)>, depart: Vec<i32>) -> std::path::PathBuf {
    let mut fields: Vec<Field> = cols
        .iter()
        .map(|(n, _)| Field::new(*n, DataType::Int64, false))
        .collect();
    fields.push(Field::new("depart_s", DataType::Int32, false));
    let mut arrays: Vec<ArrayRef> = cols
        .into_iter()
        .map(|(_, v)| Arc::new(Int64Array::from(v)) as ArrayRef)
        .collect();
    arrays.push(Arc::new(Int32Array::from(depart)));
    let batch = RecordBatch::try_new(Arc::new(Schema::new(fields)), arrays).unwrap();
    let path = std::env::temp_dir().join(format!("pt_{name}_{}.parquet", std::process::id()));
    write_parquet(File::create(&path).unwrap(), &batch).unwrap();
    path
}

#[test]
fn lecture_d_une_liste_de_trajets_par_origin_edge() {
    // Couloir : aretes 0, 1, 2 ; noeuds 0..3. Les colonnes node_id valent 3 (pas une arete) :
    // les lire comme edge_id ferait echouer la lecture.
    let net = Network::corridor(&[(100.0, 1, 36.0, 1.0); 3]).unwrap();
    let path = trips_file(
        "trips_ok",
        vec![
            ("origin", vec![3, 3]),
            ("destination", vec![3, 3]),
            ("origin_edge", vec![1, 0]),
            ("destination_edge", vec![2, 2]),
        ],
        vec![30_000, 29_000],
    );
    let t = read_trips(&path, &net).unwrap();
    assert_eq!(
        t,
        vec![
            Trip {
                origin: 0,
                dest: 2,
                depart_s: 29_000.0
            },
            Trip {
                origin: 1,
                dest: 2,
                depart_s: 30_000.0
            },
        ]
    );
    std::fs::remove_file(&path).ok();
}

#[test]
fn lecture_des_trajets_refuse_un_edge_id_inconnu_ou_une_colonne_absente() {
    let net = Network::corridor(&[(100.0, 1, 36.0, 1.0); 3]).unwrap();
    // edge_id inconnu : erreur, pas de trajet silencieusement perdu.
    let bad = trips_file(
        "trips_bad",
        vec![("origin_edge", vec![9]), ("destination_edge", vec![2])],
        vec![0],
    );
    assert!(matches!(
        read_trips(&bad, &net),
        Err(EngineError::Invalid(m)) if m.contains("edge_id inconnu 9")
    ));
    // Ancien format (origin / destination seuls, node_id) : colonne absente, erreur typee.
    let old = trips_file(
        "trips_old",
        vec![("origin", vec![1]), ("destination", vec![2])],
        vec![0],
    );
    assert!(matches!(
        read_trips(&old, &net),
        Err(EngineError::Invalid(m)) if m == "colonne absente : origin_edge"
    ));
    std::fs::remove_file(&bad).ok();
    std::fs::remove_file(&old).ok();
}
