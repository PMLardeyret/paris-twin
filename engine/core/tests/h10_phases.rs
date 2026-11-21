//! H10 : audit des phases de feux (`SignalTable::audit`).

use twin_core::network::Network;
use twin_core::params::Params;
use twin_core::signals::SignalTable;

fn params() -> Params {
    Params::from_json_str(include_str!("data/params_v1.json")).unwrap()
}

#[test]
fn audit_une_ligne_par_branche_et_parts_de_vert_coherentes() {
    let net = Network::grid(4, 4, 100.0, 1, 50.0, "secondary", true).unwrap();
    let p = params();
    let sig = SignalTable::reconstruct(&net, &p).unwrap();
    let rows = sig.audit(&net);
    let expected: usize = (0..net.node_ids.len())
        .filter(|&n| net.signalized[n])
        .map(|n| net.in_edges[n].len())
        .sum();
    assert_eq!(rows.len(), expected);
    for r in &rows {
        assert_eq!(r.n_branches, net.in_edges[r.node].len());
        assert_eq!(net.edges[r.edge].to, r.node);
        let k = r
            .phase
            .expect("toute branche d'un noeud a feux a une phase");
        assert!(k < r.n_phases);
        let share = r.green_share().unwrap();
        assert!(share > 0.0 && share < 1.0);
        // Coherence avec la table : la part de vert integree sur un cycle egale g / C.
        let c = r.cycle_s.unwrap();
        let mut acc = 0.0;
        let mut t = 0.0;
        while t < c {
            acc += sig.green_fraction(r.edge, t, 1.0);
            t += 1.0;
        }
        assert!((acc / c - share).abs() < 1e-9, "{acc} / {c} contre {share}");
    }
    // Les parts de vert d'un carrefour (une branche par phase) somment a moins de 1.
    for n in (0..net.node_ids.len()).filter(|&n| net.signalized[n]) {
        let mut by_phase = std::collections::BTreeMap::new();
        for r in rows.iter().filter(|r| r.node == n) {
            by_phase.insert(r.phase.unwrap(), r.green_share().unwrap());
        }
        assert!(by_phase.values().sum::<f64>() < 1.0);
    }
}

#[test]
fn branche_retiree_du_plan_sortie_sans_phase() {
    let net = Network::grid(3, 3, 100.0, 1, 50.0, "secondary", true).unwrap();
    let p = params();
    let mut sig = SignalTable::reconstruct(&net, &p).unwrap();
    // Sabotage : la premiere arete de la premiere phase du premier plan perd son rattachement.
    let e = sig.plans[0].phases[0].edges.remove(0);
    sig.edge_signal[e] = None;
    let rows = sig.audit(&net);
    let r = rows.iter().find(|r| r.edge == e).unwrap();
    assert_eq!(r.phase, None);
    assert_eq!(r.green_share(), None);
    assert_eq!(rows.iter().filter(|r| r.phase.is_none()).count(), 1);
}
