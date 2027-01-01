//! P4 (decision PM, DEC-log P1-P10 point 4) : sous-reseau a frontiere figee, diagnostic.
//!
//! Zone = disque Lambert-93 (centre, rayon). Aretes gardees : interieures (deux extremites dans
//! le disque), d'entree (amont hors du disque, aval dedans), de sortie (amont dedans, aval hors).
//! Toute arete dont l'aval est dans le disque est gardee : un itineraire n'entre donc dans la
//! zone que par une arete d'entree.
//!
//! Demande : la liste de trajets du run de reference, itineraires a vide de Paris entier (ceux de
//! l'iteration 0 du run de reference : `routing_costs`, meme regle des demi-tours), decoupes en
//! troncons maximaux dans la zone. Chaque troncon garde son itineraire exact (pas de re-routage
//! dans le sous-reseau).
//! - Troncon commencant a l'origine du trajet : depart du trajet, inchange.
//! - Troncon venant de l'exterieur (premiere arete = arete d'entree) : instant d'injection
//!   determine par le run de reference. Pour l'arete d'entree e et l'heure h, quota
//!   q = max(0, sorties de e dans A pendant h - departs de la demande ayant e pour origine dans h).
//!   Les troncons de e, tries par heure d'entree a vide, sont pris dans l'ordre (premier arrive,
//!   premier servi) ; les q de l'heure h sont repartis uniformement sur l'heure, avances du temps
//!   moyen passe sur e dans A cette heure-la (longueur / vitesse de sortie), au plus tot au debut
//!   de la fenetre. Reserve epuisee : les itineraires de la reserve de e sont reutilises dans
//!   l'ordre (complement, compte) ; reserve vide : quota non injecte (deficit, compte).
//! - Aretes de sortie : sortie en fin d'itineraire plafonnee au debit horaire de l'arete dans A
//!   (twin_core::sim::ExitCaps), avec le credit d'ecoulement de l'arete (feu, capacite).

use anyhow::{bail, Context};
use std::collections::{BTreeMap, HashMap};
use std::path::Path;
use twin_core::demand::Trip;
use twin_core::io::{col_f64, col_i64, read_parquet};
use twin_core::network::Network;
use twin_core::routing::Routes;
use twin_core::sim::ExitCaps;

/// Role d'une arete gardee.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Role {
    Interieur,
    Entree,
    Sortie,
}

impl Role {
    pub fn label(self) -> &'static str {
        match self {
            Role::Interieur => "interieur",
            Role::Entree => "entree",
            Role::Sortie => "sortie",
        }
    }
}

/// Disque Lambert-93 (m).
#[derive(Debug, Clone, Copy)]
pub struct Zone {
    pub cx: f64,
    pub cy: f64,
    pub r: f64,
}

impl Zone {
    pub fn from_args(v: &[f64]) -> anyhow::Result<Self> {
        let [cx, cy, r] = v else {
            bail!("--frozen-zone : trois valeurs X,Y,R (Lambert-93, m)");
        };
        if !(cx.is_finite() && cy.is_finite() && r.is_finite() && *r > 0.0) {
            bail!("--frozen-zone : valeurs finies, rayon > 0");
        }
        Ok(Self {
            cx: *cx,
            cy: *cy,
            r: *r,
        })
    }

    fn inside(&self, (x, y): (f64, f64)) -> bool {
        (x - self.cx).hypot(y - self.cy) <= self.r
    }

    /// Role de chaque arete du reseau (None : hors sous-reseau).
    pub fn roles(&self, net: &Network) -> Vec<Option<Role>> {
        net.edges
            .iter()
            .map(|e| {
                match (
                    self.inside(net.node_xy[e.from]),
                    self.inside(net.node_xy[e.to]),
                ) {
                    (true, true) => Some(Role::Interieur),
                    (false, true) => Some(Role::Entree),
                    (true, false) => Some(Role::Sortie),
                    (false, false) => None,
                }
            })
            .collect()
    }
}

/// Sorties horaires du run de reference : (edge_id, heure) -> (vehicules sortis, vitesse km/h).
pub struct RefFlows {
    pub by_edge_hour: HashMap<(i32, i64), (f64, Option<f64>)>,
}

impl RefFlows {
    pub fn read(path: &Path, seed: u64) -> anyhow::Result<Self> {
        let b = read_parquet(path).with_context(|| format!("lecture de {path:?}"))?;
        let id = col_i64(&b, "edge_id")?;
        let hour = col_i64(&b, "hour")?;
        let sd = col_i64(&b, "seed")?;
        let flow = col_f64(&b, "flow_veh")?;
        let speed = col_f64(&b, "speed_kmh")?;
        let mut by_edge_hour = HashMap::new();
        for i in 0..id.len() {
            let (Some(e), Some(h), Some(s), Some(q)) = (id[i], hour[i], sd[i], flow[i]) else {
                bail!("{path:?} ligne {i} : edge_id, hour, seed ou flow_veh nul");
            };
            if u64::try_from(s).ok() != Some(seed) {
                continue;
            }
            let e = i32::try_from(e).with_context(|| format!("edge_id {e}"))?;
            by_edge_hour.insert((e, h), (q, speed[i]));
        }
        if by_edge_hour.is_empty() {
            bail!("{path:?} : aucune ligne pour la graine {seed}");
        }
        Ok(Self { by_edge_hour })
    }

    fn get(&self, edge_id: i32, h: i64) -> (f64, Option<f64>) {
        self.by_edge_hour
            .get(&(edge_id, h))
            .copied()
            .unwrap_or((0.0, None))
    }
}

/// Bilan horaire de l'injection (une ligne par heure de la fenetre).
#[derive(Debug, Clone, Default)]
pub struct HourInjection {
    pub hour: i64,
    /// Sorties des aretes d'entree dans A.
    pub a_entree: f64,
    /// Departs de la demande dont l'origine est une arete d'entree.
    pub origine_entree: u64,
    /// Quotas venant de l'exterieur (somme sur les aretes d'entree).
    pub quota: u64,
    pub injectes_reserve: u64,
    pub injectes_complement: u64,
    pub deficit: u64,
    /// Troncons commencant a l'origine du trajet (toute la zone), departs dans l'heure.
    pub origine_zone: u64,
    /// Plafonds des aretes de sortie (somme, veh/h).
    pub plafond_sortie: f64,
}

/// Demande et plafonds du sous-reseau.
pub struct Prepared {
    pub trips: Vec<Trip>,
    pub routes: Routes,
    pub caps: ExitCaps,
    pub hours: Vec<HourInjection>,
    /// Troncons venant de l'exterieur dans la reserve (fenetre de departs des trajets).
    pub reserve: usize,
    /// Troncons de la reserve non injectes (encore a l'exterieur a la fin de la fenetre dans A).
    pub reserve_non_injectee: usize,
}

/// Troncon venant de l'exterieur : (heure d'entree a vide, indice de trajet, itineraire parent).
type Outer = (f64, usize, Vec<u32>);

/// Prepare la demande du sous-reseau. `routes` : itineraires de `trips` sur Paris entier ;
/// `cost` : couts de routage (heure d'entree a vide) ; `edge_map` : parent -> sous-reseau.
#[allow(clippy::too_many_arguments)]
pub fn prepare(
    net: &Network,
    trips: &[Trip],
    routes: &Routes,
    cost: &[f64],
    roles: &[Option<Role>],
    edge_map: &[Option<usize>],
    n_sub: usize,
    a: &RefFlows,
    start_s: f64,
    end_s: f64,
) -> anyhow::Result<Prepared> {
    let h0 = (start_s / 3600.0).floor() as i64;
    let h1 = (end_s / 3600.0).ceil() as i64;
    let hidx = |t: f64| ((t / 3600.0).floor() as i64 - h0) as usize;
    let mut hours: Vec<HourInjection> = (h0..h1)
        .map(|hour| HourInjection {
            hour,
            ..HourInjection::default()
        })
        .collect();
    let sub = |e: u32| -> anyhow::Result<u32> {
        match edge_map[e as usize] {
            Some(s) => Ok(s as u32),
            None => bail!("arete {e} hors sous-reseau dans un troncon"),
        }
    };
    let mut path_id: BTreeMap<Vec<u32>, u32> = BTreeMap::new();
    let mut paths: Vec<Vec<u32>> = Vec::new();
    let mut out_trips = Vec::new();
    let mut trip_route = Vec::new();
    let mut push = |p: &[u32], depart_s: f64| -> anyhow::Result<()> {
        let sp: Vec<u32> = p.iter().map(|&e| sub(e)).collect::<anyhow::Result<_>>()?;
        let k = match path_id.get(&sp) {
            Some(&k) => k,
            None => {
                let k = paths.len() as u32;
                path_id.insert(sp.clone(), k);
                paths.push(sp.clone());
                k
            }
        };
        out_trips.push(Trip {
            origin: sp[0] as usize,
            dest: sp[sp.len() - 1] as usize,
            depart_s,
        });
        trip_route.push(Some(k));
        Ok(())
    };
    // 1. Decoupe : troncons a l'origine (depart inchange) et reserve par arete d'entree.
    let mut outer: BTreeMap<usize, Vec<Outer>> = BTreeMap::new();
    let mut origin_on_entry: HashMap<(usize, usize), u64> = HashMap::new();
    for (ti, (t, r)) in trips.iter().zip(&routes.trip_route).enumerate() {
        let Some(r) = r else { continue };
        let path = &routes.paths[*r as usize];
        let mut elapsed = 0.0;
        let mut k = 0;
        while k < path.len() {
            if roles[path[k] as usize].is_none() {
                elapsed += cost[path[k] as usize];
                k += 1;
                continue;
            }
            let start = k;
            let entry_s = t.depart_s + elapsed;
            while k < path.len() && roles[path[k] as usize].is_some() {
                elapsed += cost[path[k] as usize];
                k += 1;
            }
            let run = &path[start..k];
            let first = run[0] as usize;
            if start == 0 {
                if t.depart_s >= start_s && t.depart_s < end_s {
                    push(run, t.depart_s)?;
                    hours[hidx(t.depart_s)].origine_zone += 1;
                    if roles[first] == Some(Role::Entree) {
                        *origin_on_entry
                            .entry((first, hidx(t.depart_s)))
                            .or_default() += 1;
                    }
                }
            } else {
                if roles[first] != Some(Role::Entree) {
                    bail!(
                        "troncon venant de l'exterieur par l'arete {} qui n'est pas une arete \
                         d'entree",
                        net.edges[first].id
                    );
                }
                outer
                    .entry(first)
                    .or_default()
                    .push((entry_s, ti, run.to_vec()));
            }
        }
    }
    // 2. Injection des troncons exterieurs selon les sorties horaires de A.
    let mut reserve = 0usize;
    let mut reserve_non_injectee = 0usize;
    let entries: Vec<usize> = (0..roles.len())
        .filter(|&e| roles[e] == Some(Role::Entree))
        .collect();
    for &e in &entries {
        let mut pool = outer.remove(&e).unwrap_or_default();
        pool.sort_by(|a, b| a.0.total_cmp(&b.0).then(a.1.cmp(&b.1)));
        reserve += pool.len();
        let mut next = 0usize;
        let mut reuse = 0usize;
        let edge = &net.edges[e];
        for (i, hrow) in hours.iter_mut().enumerate() {
            let (q_a, speed) = a.get(edge.id, hrow.hour);
            hrow.a_entree += q_a;
            let orig = origin_on_entry.get(&(e, i)).copied().unwrap_or(0);
            hrow.origine_entree += orig;
            let q = (q_a - orig as f64).max(0.0).round() as u64;
            hrow.quota += q;
            if q == 0 {
                continue;
            }
            // Temps moyen passe sur e dans A cette heure-la (vitesse d'espace des sortis).
            let shift = match speed {
                Some(v) if v > 0.0 => edge.length_m / (v / 3.6),
                _ => edge.length_m / edge.free_speed_mps,
            };
            let base = hrow.hour as f64 * 3600.0;
            for j in 0..q {
                let t_exit = base + (j as f64 + 0.5) * 3600.0 / q as f64;
                let t_in = (t_exit - shift).max(start_s);
                if next < pool.len() {
                    push(&pool[next].2, t_in)?;
                    next += 1;
                    hrow.injectes_reserve += 1;
                } else if !pool.is_empty() {
                    push(&pool[reuse % pool.len()].2, t_in)?;
                    reuse += 1;
                    hrow.injectes_complement += 1;
                } else {
                    hrow.deficit += 1;
                }
            }
        }
        reserve_non_injectee += pool.len() - next;
    }
    // 3. Plafonds des aretes de sortie : sorties horaires de l'arete dans A.
    let mut rate_vph: Vec<Option<Vec<f64>>> = vec![None; n_sub];
    for (e, r) in roles.iter().enumerate() {
        if *r != Some(Role::Sortie) {
            continue;
        }
        let Some(s) = edge_map[e] else {
            bail!("arete de sortie {} hors sous-reseau", net.edges[e].id);
        };
        let v: Vec<f64> = hours
            .iter()
            .map(|h| a.get(net.edges[e].id, h.hour).0)
            .collect();
        for (h, q) in hours.iter_mut().zip(&v) {
            h.plafond_sortie += q;
        }
        rate_vph[s] = Some(v);
    }
    // Ordre de liberation : le moteur trie par depart (ordre stable) ; rien a faire ici.
    Ok(Prepared {
        trips: out_trips,
        routes: Routes { paths, trip_route },
        caps: ExitCaps {
            first_hour: u32::try_from(h0).context("heure de debut")?,
            rate_vph,
            carry: false,
        },
        hours,
        reserve,
        reserve_non_injectee,
    })
}

/// CSV des aretes du sous-reseau (edge_id, role).
pub fn zone_csv(net: &Network, roles: &[Option<Role>]) -> String {
    let mut s = String::from("edge_id,role\n");
    for (e, r) in roles.iter().enumerate() {
        if let Some(r) = r {
            s.push_str(&format!("{},{}\n", net.edges[e].id, r.label()));
        }
    }
    s
}

/// CSV du bilan horaire de l'injection.
pub fn injection_csv(p: &Prepared) -> String {
    let mut s = String::from(
        "hour,a_sorties_entree,origine_sur_entree,quota_exterieur,injectes_reserve,\
         injectes_complement,deficit,origine_zone,plafond_sortie_vph\n",
    );
    for h in &p.hours {
        s.push_str(&format!(
            "{},{:.0},{},{},{},{},{},{},{:.0}\n",
            h.hour,
            h.a_entree,
            h.origine_entree,
            h.quota,
            h.injectes_reserve,
            h.injectes_complement,
            h.deficit,
            h.origine_zone,
            h.plafond_sortie
        ));
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;
    use twin_core::network::Edge;

    /// Ligne 0 -> 1 -> 2 -> 3 (x = 0, 100, 200, 300 m) ; zone = disque centre 150, rayon 60 :
    /// noeuds 1 et 2 dedans. e0 entree, e1 interieure, e2 sortie.
    fn ligne() -> Network {
        let edges = (0..3)
            .map(|i| Edge {
                id: 10 + i as i32,
                from: i,
                to: i + 1,
                length_m: 100.0,
                lanes: 1,
                free_speed_mps: 10.0,
                highway: "test".into(),
                capacity_factor: 1.0,
            })
            .collect();
        let xy = (0..4).map(|i| (i as f64 * 100.0, 0.0)).collect();
        Network::new((0..4).collect(), xy, vec![false; 4], edges).unwrap()
    }

    #[test]
    fn roles_quotas_complement_et_plafonds() {
        let net = ligne();
        let z = Zone {
            cx: 150.0,
            cy: 0.0,
            r: 60.0,
        };
        let roles = z.roles(&net);
        assert_eq!(
            roles,
            vec![
                Some(Role::Entree),
                Some(Role::Interieur),
                Some(Role::Sortie)
            ]
        );
        let edge_map = vec![Some(0), Some(1), Some(2)];
        // Trajet 0 : origine sur l'arete d'entree e0 ; trajet 1 : origine interieure. Aucun
        // troncon venant de l'exterieur : le quota de e0 reste en deficit.
        let trips = vec![
            Trip {
                origin: 0,
                dest: 2,
                depart_s: 18_100.0,
            },
            Trip {
                origin: 1,
                dest: 2,
                depart_s: 18_200.0,
            },
        ];
        let routes = Routes {
            paths: vec![vec![0, 1, 2], vec![1, 2]],
            trip_route: vec![Some(0), Some(1)],
        };
        let mut a = RefFlows {
            by_edge_hour: HashMap::new(),
        };
        // A : 3 sorties de e0 a 5 h (dont 1 origine), 2 sorties de e2 a 5 h.
        a.by_edge_hour.insert((10, 5), (3.0, Some(36.0)));
        a.by_edge_hour.insert((12, 5), (2.0, Some(36.0)));
        let p = prepare(
            &net, &trips, &routes, &[10.0; 3], &roles, &edge_map, 3, &a, 18_000.0, 21_600.0,
        )
        .unwrap();
        let h = &p.hours[0];
        assert_eq!((h.a_entree, h.origine_entree, h.quota), (3.0, 1, 2));
        // Reserve vide pour e0 (aucun troncon exterieur) : deficit 2.
        assert_eq!(
            (h.injectes_reserve, h.injectes_complement, h.deficit),
            (0, 0, 2)
        );
        assert_eq!(h.origine_zone, 2);
        assert_eq!(p.trips.len(), 2);
        assert_eq!(p.caps.rate_vph, vec![None, None, Some(vec![2.0])]);
        assert_eq!(p.caps.first_hour, 5);
    }

    #[test]
    fn troncons_exterieurs_injectes_selon_a_puis_complement() {
        // 0 -> 1 -> 2 -> 3 -> 4 (x = 0..400) ; zone centre 250 rayon 60 : noeuds 2, 3.
        // e0 hors zone, e1 entree, e2 interieure, e3 sortie.
        let edges = (0..4)
            .map(|i| Edge {
                id: 20 + i as i32,
                from: i,
                to: i + 1,
                length_m: 100.0,
                lanes: 1,
                free_speed_mps: 10.0,
                highway: "test".into(),
                capacity_factor: 1.0,
            })
            .collect();
        let xy = (0..5).map(|i| (i as f64 * 100.0, 0.0)).collect();
        let net = Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap();
        let roles = Zone {
            cx: 250.0,
            cy: 0.0,
            r: 60.0,
        }
        .roles(&net);
        assert_eq!(roles[0], None);
        let edge_map = vec![None, Some(0), Some(1), Some(2)];
        let trips: Vec<Trip> = (0..2)
            .map(|i| Trip {
                origin: 0,
                dest: 3,
                depart_s: 18_000.0 + f64::from(i),
            })
            .collect();
        let routes = Routes {
            paths: vec![vec![0, 1, 2, 3]],
            trip_route: vec![Some(0); 2],
        };
        let mut a = RefFlows {
            by_edge_hour: HashMap::new(),
        };
        // 3 sorties de e1 a 5 h (vitesse 36 km/h : 10 s sur e1) : 2 de la reserve, 1 complement.
        a.by_edge_hour.insert((21, 5), (3.0, Some(36.0)));
        let p = prepare(
            &net, &trips, &routes, &[10.0; 4], &roles, &edge_map, 3, &a, 18_000.0, 21_600.0,
        )
        .unwrap();
        let h = &p.hours[0];
        assert_eq!(
            (
                h.quota,
                h.injectes_reserve,
                h.injectes_complement,
                h.deficit
            ),
            (3, 2, 1, 0)
        );
        assert_eq!((p.reserve, p.reserve_non_injectee), (2, 0));
        // Instants : (j + 0,5) x 1 200 s - 10 s apres 5 h ; itineraire decoupe e1 e2 e3.
        let t: Vec<f64> = p.trips.iter().map(|x| x.depart_s).collect();
        assert_eq!(t, vec![18_590.0, 19_790.0, 20_990.0]);
        assert_eq!(p.routes.paths, vec![vec![0, 1, 2]]);
        assert_eq!(p.caps.rate_vph[2], Some(vec![0.0]));
    }
}
