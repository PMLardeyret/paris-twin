//! S2 (PROGRAMME 2.2, audit R1) : secteur a frontiere figee, flux de bordure observes.
//!
//! Sous-reseau = aretes du fichier `--sector-edges`. Roles TOPOLOGIQUES (P1-N1, re-mesure) :
//! une arete gardee est une *entree* si un de ses predecesseurs (aretes entrant dans son noeud
//! amont) n'est pas gardee, une *sortie* si un de ses successeurs n'est pas gardee. Tout
//! itineraire qui entre dans le sous-reseau le fait donc par une entree (exact par construction).
//!
//! Demande : trajets de `--trips` partis dans [debut - `LOOKBACK_S`, fin), itineraires de Paris
//! entier (couts de routage a vide), decoupes en troncons maximaux dans le sous-reseau ; chaque
//! troncon garde son itineraire exact.
//! - Troncon a l'origine du trajet (origine dans le secteur) : depart du trajet, s'il est dans la
//!   fenetre. Un depart dont l'origine est une entree compte dans le debit de cette entree.
//! - Troncon venant de l'exterieur par l'entree e, heure d'entree a vide dans l'heure h de la
//!   fenetre : il forme la *reserve* (e, h) ; a priori P(e, h) = reserve + departs a l'origine e.
//!   * Entree **observee** (ligne (e, h) du fichier de bordure) : cible C = min(M, Q),
//!     M = debit observe moyen (jours de calage), Q = capacite physique de l'arete (debit de
//!     saturation x voies x facteur de capacite, `EdgeConsts::cap_vps`, constantes de
//!     params.toml ; le feu aval agit ensuite dans la simulation). Regle PM du 28 dec. (DEC-log).
//!     Sensibilite seulement (option, defaut : aucune) : C borne en plus a [P / k, P x k].
//!     N = arrondi(C) - departs a l'origine e (>= 0) vehicules injectes, instants uniformes
//!     independants dans l'heure (processus de Poisson conditionne a N), itineraires tires dans la
//!     reserve (e, h) en conservant sa composition : chaque troncon q = N div m fois, puis
//!     N mod m troncons tires sans remise (m = taille de la reserve). Reserve (e, h) vide : reserve
//!     de e toutes heures confondues (`repli`) ; vide aussi : deficit compte.
//!   * Entree **a priori** (sans ligne) : les troncons de la reserve, a leur heure d'entree a vide.
//! - Sorties : pas de plafond venu de l'exterieur ; la sortie en fin d'itineraire sur une arete de
//!   sortie exige le credit d'ecoulement de l'arete (feu du noeud aval, capacite), voir
//!   `Sim::with_exit_signal`. Pas de remontee de file venue de l'exterieur (limite declaree).
//!
//! Tirages : un flux ChaCha8 par (graine, edge_id, heure), independant de l'ordre et des fils.

use crate::demand::Trip;
use crate::error::{invalid, Result};
use crate::io::{col_f64, col_i64, read_parquet};
use crate::network::Network;
use crate::origin_scale::{self, OriginHour, OriginItem, OriginScale};
use crate::routing::Routes;
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use std::collections::{BTreeMap, HashMap};
use std::path::Path;

/// Trajets partis au plus `LOOKBACK_S` avant la fenetre, pour la reserve des entrees de la
/// premiere heure (choix de methode, DEC-log S2 ; traversee de Paris a vide < 1 h).
pub const LOOKBACK_S: f64 = 3600.0;

/// Roles topologiques des aretes (indices du reseau parent).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Roles {
    pub entry: Vec<bool>,
    pub exit: Vec<bool>,
}

impl Roles {
    /// `keep[e]` : arete gardee. Roles sans objet (false) hors sous-reseau.
    pub fn topological(net: &Network, keep: &[bool]) -> Result<Self> {
        if keep.len() != net.edges.len() {
            return invalid("roles de bordure : masque d'aretes de mauvaise taille");
        }
        let n = net.edges.len();
        let mut entry = vec![false; n];
        let mut exit = vec![false; n];
        for (e, ed) in net.edges.iter().enumerate() {
            if !keep[e] {
                continue;
            }
            entry[e] = net.in_edges[ed.from].iter().any(|&p| !keep[p]);
            exit[e] = net.out_edges[ed.to].iter().any(|&s| !keep[s]);
        }
        Ok(Self { entry, exit })
    }

    /// Libelle du role (meme vocabulaire que `pipeline/bordure.py`).
    pub fn label(&self, e: usize) -> &'static str {
        match (self.entry[e], self.exit[e]) {
            (true, true) => "entree_sortie",
            (true, false) => "entree",
            (false, true) => "sortie",
            (false, false) => "interieur",
        }
    }
}

/// Flux observes des entrees : (arete parent, heure) -> debit moyen (veh/h) ; borne k de
/// sensibilite (None : regle principale, capacite seule).
#[derive(Debug, Clone, PartialEq)]
pub struct BorderFlows {
    pub obs: HashMap<(usize, i64), f64>,
    pub k: Option<f64>,
}

impl BorderFlows {
    pub fn new(obs: HashMap<(usize, i64), f64>, k: Option<f64>) -> Result<Self> {
        if let Some(k) = k {
            if !(k.is_finite() && k >= 1.0) {
                return invalid(format!(
                    "borne de sensibilite k invalide ({k}) : finie et >= 1"
                ));
            }
        }
        if obs.values().any(|q| !(q.is_finite() && *q >= 0.0)) {
            return invalid("debit de bordure invalide (fini et >= 0 exige)");
        }
        Ok(Self { obs, k })
    }

    /// Parquet (edge_id, hour, q_obs_vph). Arete inconnue, heure hors 0-23, doublon
    /// (arete, heure), arete qui n'est pas une entree, fichier vide : erreur. `k` : sensibilite.
    pub fn read(path: &Path, net: &Network, roles: &Roles, k: Option<f64>) -> Result<Self> {
        let b = read_parquet(path)?;
        let id = col_i64(&b, "edge_id")?;
        let hour = col_i64(&b, "hour")?;
        let q = col_f64(&b, "q_obs_vph")?;
        let eidx = net.edge_index();
        let mut obs = HashMap::new();
        for i in 0..id.len() {
            let (Some(e), Some(h), Some(q)) = (id[i], hour[i], q[i]) else {
                return invalid(format!("bordure ligne {i} : valeur nulle"));
            };
            let Some(&ei) = i32::try_from(e).ok().and_then(|x| eidx.get(&x)) else {
                return invalid(format!("bordure ligne {i} : edge_id {e} inconnu"));
            };
            if !(0..24).contains(&h) {
                return invalid(format!("bordure ligne {i} : heure {h} hors 0-23"));
            }
            if !roles.entry[ei] {
                return invalid(format!(
                    "bordure : l'arete {e} n'est pas une entree du sous-reseau"
                ));
            }
            if obs.insert((ei, h), q).is_some() {
                return invalid(format!("bordure : doublon (arete {e}, heure {h})"));
            }
        }
        if obs.is_empty() {
            return invalid("bordure : fichier vide");
        }
        Self::new(obs, k)
    }

    /// Aretes parent observees (au moins une heure).
    pub fn edges(&self) -> Vec<usize> {
        let mut v: Vec<usize> = self.obs.keys().map(|&(e, _)| e).collect();
        v.sort_unstable();
        v.dedup();
        v
    }
}

/// Source du debit d'une entree pour une heure.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    Observe,
    APriori,
}

impl Source {
    pub fn label(self) -> &'static str {
        match self {
            Source::Observe => "observe",
            Source::APriori => "a_priori",
        }
    }
}

/// Bilan d'une entree pour une heure de la fenetre.
#[derive(Debug, Clone, PartialEq)]
pub struct EntryHour {
    pub edge_id: i32,
    pub hour: i64,
    pub source: Source,
    /// Debit observe moyen (None : a priori).
    pub m_obs: Option<f64>,
    /// Troncons venant de l'exterieur dans la reserve de l'heure.
    pub reserve: u64,
    /// Departs de la demande ayant l'entree pour origine dans l'heure.
    pub origine: u64,
    /// Cible apres correction bornee (a priori : reserve + origine).
    pub cible: f64,
    /// 0 : non bornee ; 1 : capacite physique atteinte ; 2 / -2 : borne haute / basse de la
    /// sensibilite k.
    pub borne: i8,
    /// Vehicules injectes venant de l'exterieur.
    pub injectes: u64,
    /// Injections au-dela d'un usage par troncon de la reserve.
    pub reutilises: u64,
    /// Reserve de l'heure vide, reserve toutes heures utilisee.
    pub repli: bool,
    /// Quota non injecte faute de reserve.
    pub deficit: u64,
}

/// Demande du sous-reseau et bilan de bordure.
#[derive(Debug, Clone)]
pub struct Prepared {
    pub trips: Vec<Trip>,
    pub routes: Routes,
    /// Aretes de sortie (indices du sous-reseau) : sortie au credit d'ecoulement.
    pub exit_mask: Vec<bool>,
    pub rows: Vec<EntryHour>,
    /// Troncons commencant a l'origine du trajet, departs dans la fenetre (mis a l'echelle
    /// avec E5).
    pub origine_secteur: u64,
    /// E5 : bilan par heure de depart (vide sans l'option).
    pub origines: Vec<OriginHour>,
}

/// Troncon venant de l'exterieur : (heure d'entree a vide, itineraire parent).
type Tronc = (f64, Vec<u32>);

/// Graine du flux (graine, arete, heure) : finaliseur splitmix64 d'un melange par ou exclusif.
/// Le melange n'est pas injectif (deux triplets peuvent donner la meme graine) ; les flux restent
/// deterministes, et une collision ne ferait que correler deux tirages.
fn stream_seed(seed: u64, edge_id: i32, hour: i64) -> u64 {
    let mut z = seed
        ^ (u64::from(edge_id as u32) << 24)
        ^ (hour as u64).wrapping_mul(0x9E37_79B9_7F4A_7C15);
    z = z.wrapping_add(0x9E37_79B9_7F4A_7C15);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// Indices des troncons attribues a N injections dans une reserve de taille m > 0 : chacun
/// N div m fois, puis N mod m tires sans remise.
fn draw_routes(n: u64, m: usize, rng: &mut ChaCha8Rng) -> Vec<usize> {
    let q = (n / m as u64) as usize;
    let r = (n % m as u64) as usize;
    let mut out: Vec<usize> = (0..m).flat_map(|i| std::iter::repeat_n(i, q)).collect();
    let mut idx: Vec<usize> = (0..m).collect();
    for j in 0..r {
        let k = rng.random_range(j..m);
        idx.swap(j, k);
        out.push(idx[j]);
    }
    out
}

/// Prepare la demande du sous-reseau. `trips`/`routes` : trajets (partis dans
/// [start_s - LOOKBACK_S, end_s)) et itineraires de Paris entier ; `cost` : couts de routage ;
/// `keep` : aretes gardees ; `edge_map` : parent -> sous-reseau ; `cap_vph` : capacite physique
/// de chaque arete parent (veh/h).
#[allow(clippy::too_many_arguments)]
pub fn prepare(
    net: &Network,
    trips: &[Trip],
    routes: &Routes,
    cost: &[f64],
    roles: &Roles,
    edge_map: &[Option<usize>],
    n_sub: usize,
    flows: &BorderFlows,
    cap_vph: &[f64],
    start_s: f64,
    end_s: f64,
    seed: u64,
) -> Result<Prepared> {
    prepare_scaled(
        net, trips, routes, cost, roles, edge_map, n_sub, flows, cap_vph, start_s, end_s, seed,
        None,
    )
}

/// E5 (protocole v3 § 5.2 et § 9.1) : facteurs horaires des troncons nes dans le secteur et
/// classe de chaque trajet (`classes[i]` : classe de `trips[i]`).
#[derive(Debug, Clone, Copy)]
pub struct OriginScaleInput<'a> {
    pub scale: &'a OriginScale,
    pub classes: &'a [u16],
}

/// [`prepare`] avec, si `origin` est donne, la mise a l'echelle E5 des troncons nes dans le
/// secteur (`origin_scale::scale`) : chaque troncon est pousse autant de fois que son nombre de
/// copies, dans l'ordre de la decoupe, a son instant de depart ; les departs a l'origine d'une
/// entree (N = arrondi(C) - origine, P = reserve + origine) sont les departs mis a l'echelle.
/// `origin` absent : meme demande qu'avant E5, au bit pres.
#[allow(clippy::too_many_arguments)]
pub fn prepare_scaled(
    net: &Network,
    trips: &[Trip],
    routes: &Routes,
    cost: &[f64],
    roles: &Roles,
    edge_map: &[Option<usize>],
    n_sub: usize,
    flows: &BorderFlows,
    cap_vph: &[f64],
    start_s: f64,
    end_s: f64,
    seed: u64,
    origin: Option<OriginScaleInput<'_>>,
) -> Result<Prepared> {
    if !(start_s.is_finite() && end_s > start_s) {
        return invalid("bordure : fenetre invalide");
    }
    if let Some(o) = &origin {
        if o.classes.len() != trips.len() {
            return invalid("facteurs d'origine : une classe par trajet exigee");
        }
        o.scale.check_window(start_s, end_s)?;
    }
    if cap_vph.len() != net.edges.len() || cap_vph.iter().any(|c| !(c.is_finite() && *c >= 0.0)) {
        return invalid("bordure : capacites des aretes absentes ou invalides");
    }
    let h0 = (start_s / 3600.0).floor() as i64;
    let h1 = (end_s / 3600.0).ceil() as i64;
    let n_h = (h1 - h0) as usize;
    let hidx = |t: f64| ((t / 3600.0).floor() as i64 - h0) as usize;
    let sub = |e: u32| -> Result<u32> {
        match edge_map.get(e as usize).copied().flatten() {
            Some(s) => Ok(s as u32),
            None => invalid(format!("arete {e} hors sous-reseau dans un troncon")),
        }
    };
    let mut path_id: BTreeMap<Vec<u32>, u32> = BTreeMap::new();
    let mut paths: Vec<Vec<u32>> = Vec::new();
    let mut out_trips = Vec::new();
    let mut trip_route = Vec::new();
    let mut push = |p: &[u32], depart_s: f64| -> Result<()> {
        let sp: Vec<u32> = p.iter().map(|&e| sub(e)).collect::<Result<_>>()?;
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
    let keep = |e: u32| edge_map.get(e as usize).copied().flatten().is_some();
    // 1. Decoupe : troncons a l'origine (fenetre) et reserves (entree, heure).
    let mut pools: BTreeMap<usize, Vec<Vec<Tronc>>> = BTreeMap::new();
    let mut origine: HashMap<(usize, usize), u64> = HashMap::new();
    let mut origine_secteur = 0u64;
    // Troncons nes dans le secteur, dans l'ordre de la decoupe : (depart, troncon, element E5).
    let mut born: Vec<(f64, &[u32], OriginItem)> = Vec::new();
    for (i, (t, r)) in trips.iter().zip(&routes.trip_route).enumerate() {
        let Some(r) = r else { continue };
        if !(t.depart_s >= start_s - LOOKBACK_S && t.depart_s < end_s) {
            continue;
        }
        let path = &routes.paths[*r as usize];
        let mut elapsed = 0.0;
        let mut k = 0;
        while k < path.len() {
            if !keep(path[k]) {
                elapsed += cost[path[k] as usize];
                k += 1;
                continue;
            }
            let s0 = k;
            let entry_s = t.depart_s + elapsed;
            while k < path.len() && keep(path[k]) {
                elapsed += cost[path[k] as usize];
                k += 1;
            }
            let run = &path[s0..k];
            let first = run[0] as usize;
            if s0 == 0 {
                if t.depart_s >= start_s && t.depart_s < end_s {
                    let classe = origin.as_ref().map_or(0, |o| o.classes[i]);
                    born.push((
                        t.depart_s,
                        run,
                        OriginItem {
                            hidx: hidx(t.depart_s),
                            origin: first,
                            classe,
                        },
                    ));
                }
            } else {
                if !roles.entry[first] {
                    return invalid(format!(
                        "troncon venant de l'exterieur par l'arete {} qui n'est pas une entree",
                        net.edges[first].id
                    ));
                }
                if entry_s >= start_s && entry_s < end_s {
                    let pool = pools.entry(first).or_insert_with(|| vec![Vec::new(); n_h]);
                    if let Some(v) = pool.get_mut(hidx(entry_s)) {
                        v.push((entry_s, run.to_vec()));
                    }
                }
            }
        }
    }
    // 1 bis. Troncons nes dans le secteur : une fois chacun, ou copies E5.
    let (copies, origines) = match &origin {
        None => (vec![1u64; born.len()], Vec::new()),
        Some(o) => {
            let items: Vec<OriginItem> = born.iter().map(|b| b.2).collect();
            origin_scale::scale(&items, h0, n_h, o.scale, seed)?
        }
    };
    for ((depart_s, run, it), &c) in born.iter().zip(&copies) {
        for _ in 0..c {
            push(run, *depart_s)?;
        }
        origine_secteur += c;
        if c > 0 && roles.entry[it.origin] {
            *origine.entry((it.origin, it.hidx)).or_default() += c;
        }
    }
    // 2. Injection par entree et par heure (entrees dans l'ordre des indices parent).
    let mut rows = Vec::new();
    for e in (0..net.edges.len()).filter(|&e| roles.entry[e]) {
        let empty = vec![Vec::new(); n_h];
        let pool = pools.get(&e).unwrap_or(&empty);
        let all: Vec<&Tronc> = pool.iter().flatten().collect();
        let id = net.edges[e].id;
        for (i, ph) in pool.iter().enumerate() {
            let hour = h0 + i as i64;
            let orig = origine.get(&(e, i)).copied().unwrap_or(0);
            let p = ph.len() as u64 + orig;
            let mut row = EntryHour {
                edge_id: id,
                hour,
                source: Source::APriori,
                m_obs: None,
                reserve: ph.len() as u64,
                origine: orig,
                cible: p as f64,
                borne: 0,
                injectes: 0,
                reutilises: 0,
                repli: false,
                deficit: 0,
            };
            let Some(&m) = flows.obs.get(&(e, hour.rem_euclid(24))) else {
                for (t_in, run) in ph {
                    push(run, *t_in)?;
                }
                row.injectes = ph.len() as u64;
                rows.push(row);
                continue;
            };
            let q = cap_vph[e];
            let mut c = m.min(q);
            row.borne = if m > q { 1 } else { 0 };
            if let Some(k) = flows.k {
                let (lo, hi) = (p as f64 / k, p as f64 * k);
                if c < lo {
                    row.borne = -2;
                } else if c > hi {
                    row.borne = 2;
                }
                c = c.clamp(lo, hi);
            }
            row.source = Source::Observe;
            row.m_obs = Some(m);
            row.cible = c;
            let n = (c.round() as u64).saturating_sub(orig);
            let src: Vec<&Tronc> = if !ph.is_empty() {
                ph.iter().collect()
            } else {
                row.repli = n > 0 && !all.is_empty();
                all.clone()
            };
            if src.is_empty() {
                row.deficit = n;
                rows.push(row);
                continue;
            }
            let mut rng = ChaCha8Rng::seed_from_u64(stream_seed(seed, id, hour));
            let base = (hour as f64 * 3600.0).max(start_s);
            let span = ((hour + 1) as f64 * 3600.0).min(end_s) - base;
            for j in draw_routes(n, src.len(), &mut rng) {
                let t_in = base + rng.random::<f64>() * span;
                push(&src[j].1, t_in)?;
            }
            row.injectes = n;
            row.reutilises = n.saturating_sub(src.len() as u64);
            rows.push(row);
        }
    }
    let mut exit_mask = vec![false; n_sub];
    for (e, &x) in roles.exit.iter().enumerate() {
        if x {
            let Some(s) = edge_map.get(e).copied().flatten() else {
                return invalid(format!("sortie {} hors sous-reseau", net.edges[e].id));
            };
            exit_mask[s] = true;
        }
    }
    Ok(Prepared {
        trips: out_trips,
        routes: Routes { paths, trip_route },
        exit_mask,
        rows,
        origine_secteur,
        origines,
    })
}

/// E1 (protocole v3 § 9) : capacites parent (veh/h) utilisees pour la borne Q des entrees
/// observees, avec les aretes surchargees du sous-reseau (`changed`, indices du sous-reseau)
/// remplacees par leur capacite surchargee (`sub_cap_vps`, veh/s, `EdgeConsts` du sous-reseau
/// surcharge). Les autres valeurs sont copiees telles quelles (sans surcharge : identiques au
/// bit pres). L'affectation statique n'utilise jamais ce vecteur.
pub fn override_capacity(
    cap_vph: &[f64],
    edge_map: &[Option<usize>],
    changed: &[usize],
    sub_cap_vps: &[f64],
) -> Result<Vec<f64>> {
    if edge_map.len() != cap_vph.len() {
        return invalid("capacites surchargees : tailles incoherentes");
    }
    let mut parent = vec![None; sub_cap_vps.len()];
    for (e, s) in edge_map.iter().enumerate() {
        if let Some(s) = *s {
            match parent.get_mut(s) {
                Some(p) => *p = Some(e),
                None => return invalid("capacites surchargees : indice de sous-reseau invalide"),
            }
        }
    }
    let mut out = cap_vph.to_vec();
    for &s in changed {
        let (Some(Some(e)), Some(c)) = (parent.get(s), sub_cap_vps.get(s)) else {
            return invalid("capacites surchargees : arete surchargee hors sous-reseau");
        };
        out[*e] = c * 3600.0;
    }
    Ok(out)
}

/// E6 (protocole v3 § 5.1 et § 9) : une cellule de l'incidence a priori. `source` : edge_id
/// parent de l'entree pour un troncon venant de l'exterieur (reserve), `None` = « interne »
/// (troncon ne a l'origine du trajet dans le secteur, depart dans la fenetre, y compris quand
/// l'origine est une entree) ; `h_entree` : heure d'entree a vide (interne : heure de depart) ;
/// `h_passage` : heure d'entree a vide sur l'arete `edge_id` (parent) ; `n` : troncons.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub struct IncidenceRow {
    pub source: Option<i32>,
    pub classe: u16,
    pub h_entree: i64,
    pub edge_id: i32,
    pub h_passage: i64,
    pub n: u64,
}

/// E6 : incidence a priori des troncons du sous-reseau, meme decoupe que l'etape 1 de
/// [`prepare`] (memes trajets, memes itineraires, memes heures a vide, memes filtres de fenetre),
/// sans aucun tirage ni simulation. `classes[i]` : classe du trajet `trips[i]`. Chaque troncon
/// compte 1 sur chaque arete de son parcours. Lignes triees par (source, classe, h_entree,
/// edge_id, h_passage), interne en tete.
#[allow(clippy::too_many_arguments)]
pub fn incidence(
    net: &Network,
    trips: &[Trip],
    classes: &[u16],
    routes: &Routes,
    cost: &[f64],
    roles: &Roles,
    edge_map: &[Option<usize>],
    start_s: f64,
    end_s: f64,
) -> Result<Vec<IncidenceRow>> {
    if classes.len() != trips.len() {
        return invalid("incidence : une classe par trajet exigee");
    }
    if !(start_s.is_finite() && end_s > start_s) {
        return invalid("incidence : fenetre invalide");
    }
    let hour = |t: f64| (t / 3600.0).floor() as i64;
    let keep = |e: u32| edge_map.get(e as usize).copied().flatten().is_some();
    let mut cells: BTreeMap<(Option<i32>, u16, i64, i32, i64), u64> = BTreeMap::new();
    for ((t, r), &cl) in trips.iter().zip(&routes.trip_route).zip(classes) {
        let Some(r) = r else { continue };
        if !(t.depart_s >= start_s - LOOKBACK_S && t.depart_s < end_s) {
            continue;
        }
        let path = &routes.paths[*r as usize];
        let mut elapsed = 0.0;
        let mut k = 0;
        while k < path.len() {
            if !keep(path[k]) {
                elapsed += cost[path[k] as usize];
                k += 1;
                continue;
            }
            let s0 = k;
            let entry_s = t.depart_s + elapsed;
            let first = path[s0] as usize;
            let head = if s0 == 0 {
                (t.depart_s >= start_s && t.depart_s < end_s).then_some((None, hour(t.depart_s)))
            } else {
                if !roles.entry[first] {
                    return invalid(format!(
                        "incidence : troncon venant de l'exterieur par l'arete {} qui n'est pas \
                         une entree",
                        net.edges[first].id
                    ));
                }
                (entry_s >= start_s && entry_s < end_s)
                    .then_some((Some(net.edges[first].id), hour(entry_s)))
            };
            while k < path.len() && keep(path[k]) {
                if let Some((src, h_in)) = head {
                    let id = net.edges[path[k] as usize].id;
                    *cells
                        .entry((src, cl, h_in, id, hour(t.depart_s + elapsed)))
                        .or_default() += 1;
                }
                elapsed += cost[path[k] as usize];
                k += 1;
            }
        }
    }
    Ok(cells
        .into_iter()
        .map(
            |((source, classe, h_entree, edge_id, h_passage), n)| IncidenceRow {
                source,
                classe,
                h_entree,
                edge_id,
                h_passage,
                n,
            },
        )
        .collect())
}

/// E6 : table Arrow de l'incidence, une ligne par (graine, source, classe, h_entree, edge_id,
/// h_passage) : `seed` (u64 ; les itineraires discrets de l'affectation statique dependent de
/// la graine), `source` (texte : edge_id de l'entree, ou « interne »), `classe` (texte),
/// `h_entree`, `edge_id`, `h_passage` (i32), `n` (u64).
pub fn incidence_batch(
    per_seed: &[(u64, Vec<IncidenceRow>)],
    class_names: &[String],
) -> Result<arrow::record_batch::RecordBatch> {
    use arrow::array::{ArrayRef, Int32Array, StringArray, UInt64Array};
    use arrow::datatypes::{DataType, Field, Schema};
    use std::sync::Arc;
    let n: usize = per_seed.iter().map(|(_, r)| r.len()).sum();
    let (mut seed, mut src, mut cls) = (
        Vec::with_capacity(n),
        Vec::with_capacity(n),
        Vec::with_capacity(n),
    );
    let (mut h_in, mut edge, mut h_pass, mut cnt) = (
        Vec::with_capacity(n),
        Vec::with_capacity(n),
        Vec::with_capacity(n),
        Vec::with_capacity(n),
    );
    let h32 = |h: i64| -> Result<i32> {
        i32::try_from(h).or_else(|_| invalid(format!("incidence : heure {h} hors bornes")))
    };
    for (s, rows) in per_seed {
        for r in rows {
            let Some(c) = class_names.get(usize::from(r.classe)) else {
                return invalid("incidence : indice de classe hors bornes");
            };
            seed.push(*s);
            src.push(
                r.source
                    .map_or_else(|| "interne".to_string(), |e| e.to_string()),
            );
            cls.push(c.clone());
            h_in.push(h32(r.h_entree)?);
            edge.push(r.edge_id);
            h_pass.push(h32(r.h_passage)?);
            cnt.push(r.n);
        }
    }
    let schema = Arc::new(Schema::new(vec![
        Field::new("seed", DataType::UInt64, false),
        Field::new("source", DataType::Utf8, false),
        Field::new("classe", DataType::Utf8, false),
        Field::new("h_entree", DataType::Int32, false),
        Field::new("edge_id", DataType::Int32, false),
        Field::new("h_passage", DataType::Int32, false),
        Field::new("n", DataType::UInt64, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(UInt64Array::from(seed)),
        Arc::new(StringArray::from(src)),
        Arc::new(StringArray::from(cls)),
        Arc::new(Int32Array::from(h_in)),
        Arc::new(Int32Array::from(edge)),
        Arc::new(Int32Array::from(h_pass)),
        Arc::new(UInt64Array::from(cnt)),
    ];
    Ok(arrow::record_batch::RecordBatch::try_new(schema, cols)?)
}

/// CSV du bilan de bordure (une ligne par entree et par heure).
pub fn rows_csv(rows: &[EntryHour]) -> String {
    let mut s = String::from(
        "edge_id,hour,source,m_obs_vph,reserve,origine,cible,borne,injectes,reutilises,repli,deficit\n",
    );
    for r in rows {
        s.push_str(&format!(
            "{},{},{},{},{},{},{:.3},{},{},{},{},{}\n",
            r.edge_id,
            r.hour,
            r.source.label(),
            r.m_obs.map_or(String::new(), |m| format!("{m:.3}")),
            r.reserve,
            r.origine,
            r.cible,
            r.borne,
            r.injectes,
            r.reutilises,
            r.repli,
            r.deficit
        ));
    }
    s
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::network::Edge;

    /// Ligne 0 -> 1 -> 2 -> 3 -> 4 ; gardees e1, e2, e3 : e1 entree, e3 sortie.
    fn ligne() -> Network {
        let edges = (0..4)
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
        let xy = (0..5).map(|i| (i as f64 * 100.0, 0.0)).collect();
        Network::new((0..5).collect(), xy, vec![false; 5], edges).unwrap()
    }

    fn keep() -> Vec<bool> {
        vec![false, true, true, false]
    }

    #[test]
    fn roles_topologiques() {
        let net = ligne();
        let r = Roles::topological(&net, &keep()).unwrap();
        assert_eq!(r.entry, vec![false, true, false, false]);
        assert_eq!(r.exit, vec![false, false, true, false]);
        assert_eq!(r.label(1), "entree");
        assert_eq!(r.label(2), "sortie");
        // Une arete seule gardee : entree et sortie a la fois.
        let r = Roles::topological(&net, &[false, true, false, false]).unwrap();
        assert_eq!(r.label(1), "entree_sortie");
        assert!(Roles::topological(&net, &[true]).is_err());
    }

    fn scene(n_trips: usize) -> (Network, Vec<Trip>, Routes, Roles, Vec<Option<usize>>) {
        let net = ligne();
        let roles = Roles::topological(&net, &keep()).unwrap();
        let trips = (0..n_trips)
            .map(|i| Trip {
                origin: 0,
                dest: 3,
                depart_s: 28_800.0 + 10.0 * i as f64,
            })
            .collect();
        let routes = Routes {
            paths: vec![vec![0, 1, 2, 3]],
            trip_route: vec![Some(0); n_trips],
        };
        (
            net,
            trips,
            routes,
            roles,
            vec![None, Some(0), Some(1), None],
        )
    }

    /// Capacite physique de e1 : 20 veh/h.
    fn run(n_trips: usize, m: Option<f64>, k: Option<f64>, seed: u64) -> Prepared {
        let (net, trips, routes, roles, map) = scene(n_trips);
        let mut obs = HashMap::new();
        if let Some(m) = m {
            obs.insert((1usize, 8i64), m);
        }
        let flows = BorderFlows::new(obs, k).unwrap();
        let cap = [1000.0, 20.0, 1000.0, 1000.0];
        prepare(
            &net, &trips, &routes, &[10.0; 4], &roles, &map, 2, &flows, &cap, 28_800.0, 32_400.0,
            seed,
        )
        .unwrap()
    }

    #[test]
    fn a_priori_inchange_et_sortie_marquee() {
        let p = run(5, None, None, 1);
        assert_eq!(p.rows.len(), 1);
        let r = &p.rows[0];
        assert_eq!(
            (r.source, r.reserve, r.injectes, r.borne),
            (Source::APriori, 5, 5, 0)
        );
        // Entree a l'heure a vide : depart + cout de e0 (10 s).
        let t: Vec<f64> = p.trips.iter().map(|x| x.depart_s).collect();
        assert_eq!(t, vec![28_810.0, 28_820.0, 28_830.0, 28_840.0, 28_850.0]);
        assert_eq!(p.routes.paths, vec![vec![0, 1]]);
        assert_eq!(p.exit_mask, vec![false, true]);
    }

    #[test]
    fn observe_borne_et_reutilise() {
        // Regle principale : flux observe, borne par la seule capacite (20 veh/h). P = 4.
        let p = run(4, Some(6.0), None, 1);
        let r = &p.rows[0];
        assert_eq!(
            (r.source, r.borne, r.injectes, r.reutilises),
            (Source::Observe, 0, 6, 2)
        );
        assert_eq!(p.trips.len(), 6);
        let p = run(4, Some(15.0), None, 1);
        assert_eq!((p.rows[0].borne, p.rows[0].injectes), (0, 15));
        let p = run(4, Some(100.0), None, 1);
        assert_eq!((p.rows[0].borne, p.rows[0].injectes), (1, 20));
        // Sensibilite k = 2 : cible dans [2, 8] apres la capacite.
        let p = run(4, Some(15.0), Some(2.0), 1);
        assert_eq!((p.rows[0].borne, p.rows[0].injectes), (2, 8));
        let p = run(4, Some(0.4), Some(2.0), 1);
        assert_eq!((p.rows[0].borne, p.rows[0].injectes), (-2, 2));
        // Instants dans l'heure 8.
        assert!(p
            .trips
            .iter()
            .all(|t| (28_800.0..32_400.0).contains(&t.depart_s)));
        // Reserve vide : rien a tirer, quota en deficit (regle principale) ; avec k, a priori 0
        // donne une cible nulle.
        let p = run(0, Some(12.0), None, 1);
        assert_eq!(
            (p.rows[0].borne, p.rows[0].injectes, p.rows[0].deficit),
            (0, 0, 12)
        );
        let p = run(0, Some(12.0), Some(2.0), 1);
        assert_eq!(
            (p.rows[0].borne, p.rows[0].injectes, p.rows[0].deficit),
            (2, 0, 0)
        );
    }

    #[test]
    fn tirages_deterministes_par_graine() {
        let a = run(4, Some(7.0), None, 3);
        let b = run(4, Some(7.0), None, 3);
        let c = run(4, Some(7.0), None, 4);
        let t = |p: &Prepared| {
            p.trips
                .iter()
                .map(|x| x.depart_s.to_bits())
                .collect::<Vec<_>>()
        };
        assert_eq!(t(&a), t(&b));
        assert_ne!(t(&a), t(&c));
    }

    #[test]
    fn composition_de_la_reserve_conservee() {
        let mut rng = ChaCha8Rng::seed_from_u64(1);
        let v = draw_routes(10, 4, &mut rng);
        let mut n = [0usize; 4];
        for i in v {
            n[i] += 1;
        }
        // 10 = 2 x 4 + 2 : chaque troncon 2 ou 3 fois, deux a 3.
        assert_eq!(n.iter().sum::<usize>(), 10);
        assert!(n.iter().all(|&x| x == 2 || x == 3));
        assert_eq!(n.iter().filter(|&&x| x == 3).count(), 2);
        assert!(draw_routes(0, 3, &mut rng).is_empty());
    }

    #[test]
    fn entrees_invalides_refusees() {
        assert!(BorderFlows::new(HashMap::new(), Some(0.5)).is_err());
        assert!(BorderFlows::new(HashMap::from([((1, 8), -1.0)]), None).is_err());
        let (net, trips, routes, roles, map) = scene(1);
        let f = BorderFlows::new(HashMap::from([((1, 8), 1.0)]), None).unwrap();
        let bad = prepare(
            &net, &trips, &routes, &[10.0; 4], &roles, &map, 2, &f, &[1.0; 3], 28_800.0, 32_400.0,
            1,
        );
        assert!(bad.is_err());
    }
}
