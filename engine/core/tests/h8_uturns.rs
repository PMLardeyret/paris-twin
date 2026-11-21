//! H8 (decision PM I3, J1, J2) : regle des demi-tours dans le routage. Defaut de la bibliotheque :
//! tous interdits sauf impasses (borne) ; mode OSM (liste `uturns_osm.parquet`, defaut du CLI, la
//! liste fait foi) ; reference `PermisTous` = ancien routage. Un sous-reseau herite la decision.

use std::sync::Arc;

use arrow::array::{ArrayRef, BooleanArray, Int32Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use twin_core::demand::{synthetic_trips, Trip};
use twin_core::network::{Network, UturnMode};
use twin_core::output::write_parquet;
use twin_core::routing::{shortest_routes, td_route_timed, TdCosts, TdScratch};

fn grid() -> Network {
    Network::grid(5, 5, 200.0, 1, 50.0, "secondary", false).unwrap()
}

/// (o, r, d) : o quelconque, r son retour (demi-tour o -> r), d une autre sortie de amont(o).
/// L'itineraire le plus court o -> d (couts unitaires) est [o, r, d] si le demi-tour est permis.
fn uturn_case(net: &Network) -> (usize, usize, usize) {
    for o in 0..net.edges.len() {
        let a = net.edges[o].from;
        let b = net.edges[o].to;
        let r = net.out_edges[b]
            .iter()
            .copied()
            .find(|&f| net.edges[f].to == a);
        let d = net.out_edges[a].iter().copied().find(|&f| f != o);
        if let (Some(r), Some(d)) = (r, d) {
            return (o, r, d);
        }
    }
    panic!("pas de cas de demi-tour sur la grille");
}

fn has_uturn(net: &Network, p: &[u32]) -> bool {
    p.windows(2)
        .any(|w| net.is_uturn(w[0] as usize, w[1] as usize))
}

fn route(net: &Network, o: usize, d: usize) -> Vec<u32> {
    let trips = [Trip {
        origin: o,
        dest: d,
        depart_s: 0.0,
    }];
    let cost = vec![1.0; net.edges.len()];
    let r = shortest_routes(net, &trips, &cost);
    r.paths[r.trip_route[0].unwrap() as usize].clone()
}

fn unit_td(net: &Network) -> TdCosts {
    TdCosts {
        bin_s: 900.0,
        first_bin: 0,
        cost: vec![vec![1.0; net.edges.len()]],
    }
}

fn is_valid_chain(net: &Network, p: &[u32]) -> bool {
    p.windows(2)
        .all(|w| net.edges[w[0] as usize].to == net.edges[w[1] as usize].from)
}

#[test]
fn defaut_interdit_tout_demi_tour() {
    // Echoue si l'interdiction est neutralisee (turn_allowed toujours vrai) : l'itineraire par
    // defaut prendrait alors le demi-tour [o, r, d].
    let mut net = grid();
    assert_eq!(net.uturns.mode, UturnMode::Interdits);
    let (o, r, d) = uturn_case(&net);
    assert!(net.is_uturn(o, r) && !net.turn_allowed(o, r));
    let p = route(&net, o, d);
    assert!(is_valid_chain(&net, &p));
    assert!(
        !has_uturn(&net, &p),
        "demi-tour pris malgre l'interdiction : {p:?}"
    );
    assert!(p.len() > 3);
    let mut sc = TdScratch::new(net.node_ids.len());
    let (q, t) = td_route_timed(&net, o, d, 0.0, &unit_td(&net), &mut sc).unwrap();
    assert!(is_valid_chain(&net, &q) && !has_uturn(&net, &q));
    assert_eq!(q.first(), Some(&(o as u32)));
    assert_eq!(q.last(), Some(&(d as u32)));
    // Duree = aretes parcourues avant d (d exclue), couts unitaires.
    assert!((t - (q.len() - 1) as f64).abs() < 1e-9);
    // Reference : l'ancien routage prend le demi-tour.
    net.allow_all_uturns();
    assert_eq!(route(&net, o, d), vec![o as u32, r as u32, d as u32]);
    let (q, t) = td_route_timed(&net, o, d, 0.0, &unit_td(&net), &mut sc).unwrap();
    assert_eq!(q, vec![o as u32, r as u32, d as u32]);
    assert!((t - 2.0).abs() < 1e-9);
}

#[test]
fn impasse_permise_en_borne_la_table_osm_fait_foi() {
    // Deux noeuds, deux aretes opposees : le demi-tour est la seule sortie de chaque noeud.
    let mut net = Network::grid(2, 1, 200.0, 1, 50.0, "secondary", false).unwrap();
    assert_eq!(net.edges.len(), 2);
    assert!(net.is_uturn(0, 1));
    // Borne (tous interdits) : l'impasse reste permise.
    assert_eq!(net.uturns.mode, UturnMode::Interdits);
    assert!(net.turn_allowed(0, 1) && net.turn_allowed(1, 0));
    assert_eq!(route(&net, 0, 1), vec![0, 1]);
    // Mode OSM : la liste fait foi (decision PM J1, restriction explicite respectee meme en
    // impasse) ; trajet non routable s'il faut le demi-tour interdit.
    net.set_osm_uturns(&[]).unwrap();
    assert!(!net.turn_allowed(0, 1) && !net.turn_allowed(1, 0));
    let trips = [Trip {
        origin: 0,
        dest: 1,
        depart_s: 0.0,
    }];
    assert!(shortest_routes(&net, &trips, &[1.0, 1.0]).trip_route[0].is_none());
    net.set_osm_uturns(&[(0, 1)]).unwrap();
    assert!(net.turn_allowed(0, 1) && !net.turn_allowed(1, 0));
    assert_eq!(route(&net, 0, 1), vec![0, 1]);
    // En 5 x 5, aucune impasse : le defaut interdit tout demi-tour (aucun n'est seule sortie).
    let g = grid();
    for (e, f) in g.uturn_pairs() {
        assert!(g.out_edges[g.edges[e].to].len() > 1);
        assert!(!g.turn_allowed(e, f));
    }
}

#[test]
fn mode_osm_permet_seulement_les_couples_listes() {
    let mut net = grid();
    let (o, r, d) = uturn_case(&net);
    net.set_osm_uturns(&[(o, r)]).unwrap();
    assert_eq!(net.uturns.mode, UturnMode::Osm);
    assert!(net.turn_allowed(o, r));
    assert_eq!(route(&net, o, d), vec![o as u32, r as u32, d as u32]);
    // Un autre demi-tour reste interdit.
    let other = net
        .uturn_pairs()
        .into_iter()
        .find(|&p| p != (o, r))
        .unwrap();
    assert!(!net.turn_allowed(other.0, other.1));
    // Un couple qui n'est pas un demi-tour est refuse.
    let not_u = net.out_edges[net.edges[o].to]
        .iter()
        .copied()
        .find(|&f| f != r)
        .unwrap();
    assert!(net.set_osm_uturns(&[(o, not_u)]).is_err());
}

#[test]
fn osm_tout_permis_equivaut_a_la_reference_en_cout() {
    // Routage par aretes avec tous les demi-tours permis = meme cout optimal que l'ancien
    // routage par noeuds (les itineraires peuvent differer par le departage).
    let mut a = grid();
    a.allow_all_uturns();
    let mut b = grid();
    let all = b.uturn_pairs();
    b.set_osm_uturns(&all).unwrap();
    let trips = synthetic_trips(&a, 400, 0.0, 3600.0, &[], 3);
    let cost: Vec<f64> = (0..a.edges.len())
        .map(|e| 10.0 + (e * 7 % 13) as f64)
        .collect();
    let ra = shortest_routes(&a, &trips, &cost);
    let rb = shortest_routes(&b, &trips, &cost);
    let c = |p: &[u32]| p.iter().map(|&e| cost[e as usize]).sum::<f64>();
    for k in 0..trips.len() {
        let pa = &ra.paths[ra.trip_route[k].unwrap() as usize];
        let pb = &rb.paths[rb.trip_route[k].unwrap() as usize];
        assert!((c(pa) - c(pb)).abs() < 1e-9, "trajet {k} : {pa:?} / {pb:?}");
    }
    // Avec la regle par defaut, le cout ne peut que croitre.
    let n = grid();
    let rn = shortest_routes(&n, &trips, &cost);
    let mut plus = 0;
    for k in 0..trips.len() {
        let pa = &ra.paths[ra.trip_route[k].unwrap() as usize];
        let pn = &rn.paths[rn.trip_route[k].unwrap() as usize];
        assert!(!has_uturn(&n, pn));
        assert!(c(pn) >= c(pa) - 1e-9);
        if c(pn) > c(pa) + 1e-9 {
            plus += 1;
        }
    }
    assert!(plus > 0, "aucun trajet allonge : interdiction sans effet ?");
}

fn write_uturns(path: &std::path::Path, rows: &[(i32, i32, bool)]) {
    let schema = Arc::new(Schema::new(vec![
        Field::new("from_edge_id", DataType::Int32, false),
        Field::new("to_edge_id", DataType::Int32, false),
        Field::new("autorise", DataType::Boolean, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int32Array::from(
            rows.iter().map(|r| r.0).collect::<Vec<_>>(),
        )),
        Arc::new(Int32Array::from(
            rows.iter().map(|r| r.1).collect::<Vec<_>>(),
        )),
        Arc::new(BooleanArray::from(
            rows.iter().map(|r| r.2).collect::<Vec<_>>(),
        )),
    ];
    let b = RecordBatch::try_new(schema, cols).unwrap();
    write_parquet(std::fs::File::create(path).unwrap(), &b).unwrap();
}

#[test]
fn chargement_parquet_complet_exige() {
    let mut net = grid();
    let pairs = net.uturn_pairs();
    let ids: Vec<i32> = net.edges.iter().map(|e| e.id).collect();
    let id = |e: usize| ids[e];
    // Un demi-tour sur deux permis.
    let rows: Vec<(i32, i32, bool)> = pairs
        .iter()
        .enumerate()
        .map(|(k, &(e, f))| (id(e), id(f), k % 2 == 0))
        .collect();
    let dir = std::env::temp_dir().join(format!("h8_uturns_{}", std::process::id()));
    std::fs::create_dir_all(&dir).unwrap();
    let full = dir.join("full.parquet");
    write_uturns(&full, &rows);
    let l = net.load_osm_uturns(&full).unwrap();
    assert_eq!(l.total, pairs.len());
    assert_eq!(l.allowed, pairs.len().div_ceil(2));
    assert_eq!(net.uturns.mode, UturnMode::Osm);
    for (k, &(e, f)) in pairs.iter().enumerate() {
        assert_eq!(net.turn_allowed(e, f), k % 2 == 0);
    }
    // Liste incomplete (autre reseau) : refusee, mode inchange.
    let part = dir.join("part.parquet");
    write_uturns(&part, &rows[1..]);
    let mut n2 = grid();
    assert!(n2.load_osm_uturns(&part).is_err());
    assert_eq!(n2.uturns.mode, UturnMode::Interdits);
    // Couple qui n'est pas un demi-tour : refuse.
    let (o, r, _) = uturn_case(&n2);
    let not_u = n2.out_edges[n2.edges[o].to]
        .iter()
        .copied()
        .find(|&f| f != r)
        .unwrap();
    let mut bad = rows.clone();
    bad.push((id(o), id(not_u), true));
    let badp = dir.join("bad.parquet");
    write_uturns(&badp, &bad);
    assert!(n2.load_osm_uturns(&badp).is_err());
    std::fs::remove_dir_all(&dir).unwrap();
}

#[test]
fn sous_reseau_herite_la_regle_sans_recalcul() {
    // Decision PM J2 : meme regle dans `subnetwork` et dans Paris entier. Une impasse creee par
    // la decoupe garde la decision du reseau complet (interdit) : echoue si le sous-reseau
    // recalcule la « seule sortie ».
    let keep: Vec<bool> = (0..grid().edges.len()).map(|e| e % 4 != 1).collect();
    for osm in [false, true] {
        let mut net = grid();
        let pairs = net.uturn_pairs();
        if osm {
            let allowed: Vec<(usize, usize)> = pairs.iter().copied().step_by(3).collect();
            net.set_osm_uturns(&allowed).unwrap();
        }
        let (sub, edge_map, _) = net.subnetwork(&keep).unwrap();
        assert_eq!(sub.uturns.mode, net.uturns.mode);
        let (mut compares, mut impasses_decoupe) = (0, 0);
        for &(e, f) in &pairs {
            if let (Some(se), Some(sf)) = (edge_map[e], edge_map[f]) {
                assert_eq!(sub.turn_allowed(se, sf), net.turn_allowed(e, f));
                compares += 1;
                if sub.out_edges[sub.edges[se].to].len() == 1 && !net.turn_allowed(e, f) {
                    assert!(!sub.turn_allowed(se, sf));
                    impasses_decoupe += 1;
                }
            }
        }
        assert!(compares > 0);
        assert!(
            impasses_decoupe > 0,
            "decoupe sans impasse nouvelle : test sans objet"
        );
        // Le sous-reseau ne rouvre pas ses propres impasses.
        let own: Vec<(usize, usize)> = sub
            .dead_end_uturns()
            .into_iter()
            .filter(|&(se, sf)| !sub.turn_allowed(se, sf))
            .collect();
        assert!(!own.is_empty());
    }
    let mut legacy = grid();
    legacy.allow_all_uturns();
    let (s2, _, _) = legacy.subnetwork(&keep).unwrap();
    assert_eq!(s2.uturns.mode, UturnMode::PermisTous);
}

#[test]
fn routage_identique_a_1_et_n_fils() {
    let net = grid();
    let trips = synthetic_trips(&net, 600, 0.0, 3600.0, &[], 11);
    let cost: Vec<f64> = (0..net.edges.len())
        .map(|e| 5.0 + (e * 5 % 11) as f64)
        .collect();
    let run = |n: usize| {
        rayon::ThreadPoolBuilder::new()
            .num_threads(n)
            .build()
            .unwrap()
            .install(|| shortest_routes(&net, &trips, &cost))
    };
    let (a, b) = (run(1), run(4));
    assert_eq!(a.paths, b.paths);
    assert_eq!(a.trip_route, b.trip_route);
}

#[test]
fn aretes_isolees_par_la_regle_comptees() {
    // H8 v4 (reserve b) : 0 - 1 - 2 a double sens, impasses en 0 et 2. Borne (impasses
    // permises) : rien d'isole. Liste OSM vide (impasses interdites, cas d'une restriction
    // explicite) : plus aucun cycle, 3 des 4 aretes hors de la composante retenue, comptees.
    let mut net = Network::grid(1, 3, 200.0, 1, 50.0, "secondary", false).unwrap();
    assert_eq!(net.edges.len(), 4);
    assert!(net.turn_isolated_edges().is_empty());
    net.allow_all_uturns();
    assert!(net.turn_isolated_edges().is_empty());
    net.set_osm_uturns(&[]).unwrap();
    assert_eq!(net.turn_isolated_edges().len(), 3);
    // Grille 5 x 5 sans impasse, tous demi-tours interdits : toujours connexe.
    let g = grid();
    assert!(g.turn_isolated_edges().is_empty());
}
