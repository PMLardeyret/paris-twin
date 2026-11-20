//! Plus court chemin en temps (Dijkstra un-vers-tous par noeud d'origine, parallele par rayon).
//! Un itineraire va de l'arete d'origine a l'arete de destination, toutes deux incluses.

use crate::demand::Trip;
use crate::network::{EdgeConsts, Network, UturnMode};
use crate::signals::SignalTable;
use rayon::prelude::*;
use std::cmp::Reverse;
use std::collections::{BTreeMap, BinaryHeap};

const NONE: u32 = u32::MAX;

/// (noeud source, [(indice OD, arete d'origine, arete de destination)]).
type OriginGroup = (usize, Vec<(usize, usize, usize)>);
/// (indice OD, itineraire eventuel).
type SolvedOd = (usize, Option<Vec<u32>>);

/// Itineraires uniques par couple (origine, destination) et rattachement trajet -> itineraire.
#[derive(Debug, Clone, Default)]
pub struct Routes {
    pub paths: Vec<Vec<u32>>,
    /// None : destination inatteignable (trajet compte `unroutable`, non injecte).
    pub trip_route: Vec<Option<u32>>,
}

/// Couts a vide (temps de parcours libre, s).
pub fn free_flow_costs(net: &Network, consts: &EdgeConsts) -> Vec<f64> {
    (0..net.edges.len()).map(|e| consts.free_tt[e]).collect()
}

/// Couts de routage : temps a vide + retard de feu attendu sans file. Pour une arrivee
/// uniforme dans le cycle, le retard moyen au feu est r^2 / (2 C), r = C - g le rouge
/// effectif (premier terme de Webster a faible taux de charge). Ne depend que du plan.
pub fn signal_delay_s(signals: &SignalTable, e: usize) -> f64 {
    match signals.edge_signal[e] {
        None => 0.0,
        Some((pi, k)) => {
            let pl = &signals.plans[pi as usize];
            let r = (pl.cycle_s - pl.effective_green(k as usize)).max(0.0);
            r * r / (2.0 * pl.cycle_s)
        }
    }
}

/// Couts de routage par defaut du moteur : temps a vide + retard de feu attendu.
pub fn routing_costs(net: &Network, consts: &EdgeConsts, signals: &SignalTable) -> Vec<f64> {
    (0..net.edges.len())
        .map(|e| consts.free_tt[e] + signal_delay_s(signals, e))
        .collect()
}

/// Dijkstra depuis `src` ; renvoie distances et arete predecesseur de chaque noeud.
/// Departage deterministe : (cout, noeud).
pub fn dijkstra(net: &Network, src: usize, cost: &[f64]) -> (Vec<f64>, Vec<u32>) {
    let n = net.node_ids.len();
    let mut dist = vec![f64::INFINITY; n];
    let mut pred = vec![NONE; n];
    let mut heap = BinaryHeap::new();
    dist[src] = 0.0;
    heap.push(Reverse((0f64.to_bits(), src as u32)));
    while let Some(Reverse((dbits, u))) = heap.pop() {
        let u = u as usize;
        let d = f64::from_bits(dbits);
        if d > dist[u] {
            continue;
        }
        for &e in &net.out_edges[u] {
            let v = net.edges[e].to;
            let nd = d + cost[e];
            if nd < dist[v] {
                dist[v] = nd;
                pred[v] = e as u32;
                heap.push(Reverse((nd.to_bits(), v as u32)));
            }
        }
    }
    (dist, pred)
}

/// Dijkstra par aretes (H8) depuis l'arete d'origine `o` : etiquette d'une arete = cout jusqu'a
/// son extremite aval, `o` exclue (etiquette 0), comme `dijkstra` depuis aval(o). Les
/// enchainements refuses par `Network::turn_allowed` (demi-tours) sont exclus. Departage
/// deterministe : (cout, arete). Renvoie etiquettes et arete predecesseur de chaque arete.
pub fn edge_dijkstra(net: &Network, o: usize, cost: &[f64]) -> (Vec<f64>, Vec<u32>) {
    let m = net.edges.len();
    let mut lab = vec![f64::INFINITY; m];
    let mut pred = vec![NONE; m];
    let mut heap = BinaryHeap::new();
    lab[o] = 0.0;
    heap.push(Reverse((0f64.to_bits(), o as u32)));
    while let Some(Reverse((dbits, e))) = heap.pop() {
        let e = e as usize;
        let d = f64::from_bits(dbits);
        if d > lab[e] {
            continue;
        }
        for &f in &net.out_edges[net.edges[e].to] {
            if !net.turn_allowed(e, f) {
                continue;
            }
            let nd = d + cost[f];
            if nd < lab[f] {
                lab[f] = nd;
                pred[f] = e as u32;
                heap.push(Reverse((nd.to_bits(), f as u32)));
            }
        }
    }
    (lab, pred)
}

/// Itineraire o -> d (aretes incluses) sur l'arbre de `edge_dijkstra` depuis `o`.
fn build_edge_path(o: usize, d: usize, lab: &[f64], pred: &[u32]) -> Option<Vec<u32>> {
    if o == d {
        return Some(vec![o as u32]);
    }
    if !lab[d].is_finite() {
        return None;
    }
    let mut path = vec![d as u32];
    let mut e = d;
    while e != o {
        let p = pred[e];
        if p == NONE {
            return None;
        }
        path.push(p);
        e = p as usize;
    }
    path.reverse();
    Some(path)
}

/// Calcule les itineraires de tous les trajets sur les couts donnes (>= 0), selon la regle des
/// demi-tours du reseau : `PermisTous` = ancien calcul par noeuds (reference, inchange) ;
/// sinon Dijkstra par aretes (demi-tours interdits sauf ceux permis).
pub fn shortest_routes(net: &Network, trips: &[Trip], cost: &[f64]) -> Routes {
    let mut od_index: BTreeMap<(usize, usize), usize> = BTreeMap::new();
    let mut trip_od = Vec::with_capacity(trips.len());
    for t in trips {
        let k = od_index.len();
        let idx = *od_index.entry((t.origin, t.dest)).or_insert(k);
        trip_od.push(idx);
    }
    let legacy = net.uturns.mode == UturnMode::PermisTous;
    // Groupes par noeud source (aval de l'arete d'origine) en reference, par arete d'origine
    // sinon (l'interdiction depend de l'arete d'arrivee) ; ordre deterministe.
    let mut by_src: BTreeMap<usize, Vec<(usize, usize, usize)>> = BTreeMap::new();
    for (&(o, d), &k) in &od_index {
        let key = if legacy { net.edges[o].to } else { o };
        by_src.entry(key).or_default().push((k, o, d));
    }
    let groups: Vec<OriginGroup> = by_src.into_iter().collect();
    let solved: Vec<Vec<SolvedOd>> = groups
        .par_iter()
        .map(|(src, ods)| {
            if legacy {
                let (dist, pred) = dijkstra(net, *src, cost);
                ods.iter()
                    .map(|&(k, o, d)| (k, build_path(net, *src, o, d, &dist, &pred)))
                    .collect()
            } else {
                let (lab, pred) = edge_dijkstra(net, *src, cost);
                ods.iter()
                    .map(|&(k, o, d)| (k, build_edge_path(o, d, &lab, &pred)))
                    .collect()
            }
        })
        .collect();
    let mut od_path: Vec<Option<Vec<u32>>> = vec![None; od_index.len()];
    for g in solved {
        for (k, p) in g {
            od_path[k] = p;
        }
    }
    let mut paths = Vec::new();
    let mut od_route = vec![None; od_path.len()];
    for (k, p) in od_path.into_iter().enumerate() {
        if let Some(p) = p {
            od_route[k] = Some(paths.len() as u32);
            paths.push(p);
        }
    }
    Routes {
        paths,
        trip_route: trip_od.into_iter().map(|k| od_route[k]).collect(),
    }
}

fn build_path(
    net: &Network,
    src: usize,
    o: usize,
    d: usize,
    dist: &[f64],
    pred: &[u32],
) -> Option<Vec<u32>> {
    if o == d {
        return Some(vec![o as u32]);
    }
    let target = net.edges[d].from;
    if !dist[target].is_finite() {
        return None;
    }
    let mut mid = Vec::new();
    let mut v = target;
    while v != src {
        let e = pred[v];
        if e == NONE {
            return None;
        }
        mid.push(e);
        v = net.edges[e as usize].from;
    }
    mid.reverse();
    let mut path = Vec::with_capacity(mid.len() + 2);
    path.push(o as u32);
    path.extend(mid);
    path.push(d as u32);
    Some(path)
}

/// Frontiere figee approchee (mode secteur seul) : decoupe l'itineraire de chaque trajet en
/// troncons maximaux d'aretes du secteur (`in_sector`) ; chaque troncon devient un trajet
/// (premiere arete, derniere arete) dont le depart = depart du trajet + somme des couts de
/// routage des aretes qui precedent le troncon (heure d'entree estimee a vide, pas simulee).
/// Les trajets non routables sont ignores. Resultat trie par depart (ordre stable).
pub fn cut_to_sector(
    trips: &[Trip],
    routes: &Routes,
    cost: &[f64],
    in_sector: &[bool],
) -> Vec<Trip> {
    let mut out = Vec::new();
    for (t, r) in trips.iter().zip(&routes.trip_route) {
        let Some(r) = r else { continue };
        let path = &routes.paths[*r as usize];
        let mut elapsed = 0.0;
        let mut run: Option<(usize, f64)> = None;
        let mut last = 0usize;
        for &e in path {
            let e = e as usize;
            if in_sector[e] {
                if run.is_none() {
                    run = Some((e, t.depart_s + elapsed));
                }
                last = e;
            } else if let Some((o, d)) = run.take() {
                out.push(Trip {
                    origin: o,
                    dest: last,
                    depart_s: d,
                });
            }
            elapsed += cost[e];
        }
        if let Some((o, d)) = run {
            out.push(Trip {
                origin: o,
                dest: last,
                depart_s: d,
            });
        }
    }
    out.sort_by(|a, b| a.depart_s.total_cmp(&b.depart_s));
    out
}

/// Couts de routage dependants du temps : cout[b][e] pour le pas b = [(first_bin + b) x bin_s ;
/// +bin_s) ; avant le premier pas ou apres le dernier, le pas le plus proche.
#[derive(Debug, Clone)]
pub struct TdCosts {
    pub bin_s: f64,
    pub first_bin: usize,
    pub cost: Vec<Vec<f64>>,
}

impl TdCosts {
    /// Cout de l'arete `e` pour une entree a l'instant `t`.
    pub fn at(&self, e: usize, t: f64) -> f64 {
        let b = ((t / self.bin_s).floor().max(0.0) as usize).saturating_sub(self.first_bin);
        let b = b.min(self.cost.len().saturating_sub(1));
        self.cost[b][e]
    }
}

/// Memoire de travail d'un Dijkstra dependant du temps (reutilisee entre requetes). Tableaux
/// par noeud (reference, demi-tours permis) ou par arete (H8), dimensionnes a la demande.
pub struct TdScratch {
    arr: Vec<f64>,
    pred: Vec<u32>,
    touched: Vec<usize>,
    heap: BinaryHeap<Reverse<(u64, u32)>>,
}

impl TdScratch {
    /// `n` : nombre de noeuds (ou d'aretes) ; agrandi au besoin.
    pub fn new(n: usize) -> Self {
        Self {
            arr: vec![f64::INFINITY; n],
            pred: vec![NONE; n],
            touched: Vec::new(),
            heap: BinaryHeap::new(),
        }
    }

    /// Remet a zero les etiquettes touchees ; taille au moins `n`.
    fn reset(&mut self, n: usize) {
        for &v in &self.touched {
            self.arr[v] = f64::INFINITY;
            self.pred[v] = NONE;
        }
        self.touched.clear();
        self.heap.clear();
        if self.arr.len() < n {
            self.arr.resize(n, f64::INFINITY);
            self.pred.resize(n, NONE);
        }
    }
}

/// Itineraire le plus rapide de l'arete `o` a l'arete `d` pour un depart a `t0` (le vehicule
/// parcourt `o` puis chaque arete au cout de son pas d'entree ; etiquetage par instant d'arrivee
/// aux noeuds, arret des que l'amont de `d` est fixe). Departage deterministe (instant, noeud).
/// Couts >= 0 ; les couts par pas ne sont pas FIFO en general (approximation acceptee).
pub fn td_route(
    net: &Network,
    o: usize,
    d: usize,
    t0: f64,
    costs: &TdCosts,
    sc: &mut TdScratch,
) -> Option<Vec<u32>> {
    td_route_timed(net, o, d, t0, costs, sc).map(|(p, _)| p)
}

/// Comme `td_route`, avec la duree de l'itineraire trouve (instant d'arrivee a l'amont de `d`
/// moins `t0` ; egale a `td_path_time` de cet itineraire).
pub fn td_route_timed(
    net: &Network,
    o: usize,
    d: usize,
    t0: f64,
    costs: &TdCosts,
    sc: &mut TdScratch,
) -> Option<(Vec<u32>, f64)> {
    if o == d {
        return Some((vec![o as u32], 0.0));
    }
    if net.uturns.mode != UturnMode::PermisTous {
        return td_route_edges(net, o, d, t0, costs, sc);
    }
    sc.reset(net.node_ids.len());
    let src = net.edges[o].to;
    let target = net.edges[d].from;
    let ts = t0 + costs.at(o, t0);
    sc.arr[src] = ts;
    sc.touched.push(src);
    sc.heap.push(Reverse((ts.to_bits(), src as u32)));
    let mut found = false;
    while let Some(Reverse((tbits, u))) = sc.heap.pop() {
        let u = u as usize;
        let t = f64::from_bits(tbits);
        if t > sc.arr[u] {
            continue;
        }
        if u == target {
            found = true;
            break;
        }
        for &e in &net.out_edges[u] {
            let v = net.edges[e].to;
            let nt = t + costs.at(e, t);
            if nt < sc.arr[v] {
                if sc.arr[v].is_infinite() {
                    sc.touched.push(v);
                }
                sc.arr[v] = nt;
                sc.pred[v] = e as u32;
                sc.heap.push(Reverse((nt.to_bits(), v as u32)));
            }
        }
    }
    if !found {
        return None;
    }
    let mut mid = Vec::new();
    let mut v = target;
    while v != src {
        let e = sc.pred[v];
        if e == NONE {
            return None;
        }
        mid.push(e);
        v = net.edges[e as usize].from;
    }
    mid.reverse();
    let mut path = Vec::with_capacity(mid.len() + 2);
    path.push(o as u32);
    path.extend(mid);
    path.push(d as u32);
    Some((path, sc.arr[target] - t0))
}

/// Version par aretes de `td_route_timed` (H8, demi-tours soumis a `Network::turn_allowed`) :
/// etiquette d'une arete = instant d'arrivee a son aval ; arret des que l'on fixe une arete p
/// d'aval amont(d) avec p -> d permis. Meme convention de duree (d exclue).
fn td_route_edges(
    net: &Network,
    o: usize,
    d: usize,
    t0: f64,
    costs: &TdCosts,
    sc: &mut TdScratch,
) -> Option<(Vec<u32>, f64)> {
    sc.reset(net.edges.len());
    let target = net.edges[d].from;
    let ts = t0 + costs.at(o, t0);
    sc.arr[o] = ts;
    sc.touched.push(o);
    sc.heap.push(Reverse((ts.to_bits(), o as u32)));
    let mut last = None;
    while let Some(Reverse((tbits, e))) = sc.heap.pop() {
        let e = e as usize;
        let t = f64::from_bits(tbits);
        if t > sc.arr[e] {
            continue;
        }
        if net.edges[e].to == target && net.turn_allowed(e, d) {
            last = Some(e);
            break;
        }
        for &f in &net.out_edges[net.edges[e].to] {
            if !net.turn_allowed(e, f) {
                continue;
            }
            let nt = t + costs.at(f, t);
            if nt < sc.arr[f] {
                if sc.arr[f].is_infinite() {
                    sc.touched.push(f);
                }
                sc.arr[f] = nt;
                sc.pred[f] = e as u32;
                sc.heap.push(Reverse((nt.to_bits(), f as u32)));
            }
        }
    }
    let last = last?;
    let mut path = vec![d as u32, last as u32];
    let mut e = last;
    while e != o {
        let p = sc.pred[e];
        if p == NONE {
            return None;
        }
        path.push(p);
        e = p as usize;
    }
    path.reverse();
    Some((path, sc.arr[last] - t0))
}

/// Duree d'un itineraire sur des couts dependants du temps pour un depart a `t0` : chaque arete
/// sauf la derniere au cout de son pas d'entree (meme convention que `td_route`).
pub fn td_path_time(path: &[u32], t0: f64, costs: &TdCosts) -> f64 {
    let mut t = t0;
    for &e in &path[..path.len().saturating_sub(1)] {
        t += costs.at(e as usize, t);
    }
    t - t0
}

impl Routes {
    /// Retire les itineraires que plus aucun trajet n'utilise (renumerotation dans l'ordre).
    pub fn compact(&mut self) {
        let mut used = vec![false; self.paths.len()];
        for r in self.trip_route.iter().flatten() {
            used[*r as usize] = true;
        }
        let mut new_id = vec![NONE; self.paths.len()];
        let mut k = 0u32;
        let old = std::mem::take(&mut self.paths);
        for (i, p) in old.into_iter().enumerate() {
            if used[i] {
                new_id[i] = k;
                k += 1;
                self.paths.push(p);
            }
        }
        for r in self.trip_route.iter_mut().flatten() {
            *r = new_id[*r as usize];
        }
    }
}
