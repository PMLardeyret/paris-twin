//! Simulation a files d'attente par arete (type MATSim QSim, sans trous).
//!
//! Chaque arete est une file FIFO (vehicules en mouvement + en attente) :
//! - entree si le nombre de vehicules presents est < capacite de stockage ;
//! - sortie d'un vehicule s'il a atteint l'aval (temps a vide ecoule), si l'accumulateur
//!   d'ecoulement >= 1 (credite de capacite x part de vert effectif du pas, reliquat
//!   fractionnaire reporte au vert suivant) et si son arete suivante a de la place ;
//! - un vehicule pret mais bloque par un aval plein immobilise une voie : les suivants peuvent
//!   le depasser tant qu'il reste une voie libre (au plus `voies` vehicules bloques en tete) ;
//! - regle du vehicule coince : tete bloquee par l'aval depuis >= `stuck_time_s`, elle passe
//!   quand meme si l'aval n'a pas deja un vehicule en surnombre (depassement <= 1 vehicule) ;
//!   occurrence comptee par arete et par heure ;
//! - N1 (decision PM) : interblocage circulaire. Si la tete bloquee d'une arete appartient a un
//!   anneau ferme d'aretes pleines (chaque tete prete attend l'arete suivante de l'anneau, pleine)
//!   et que toutes les tetes de l'anneau sont bloquees depuis >= `cycle_stuck_time_s` (30 s par
//!   defaut), l'anneau tourne d'un vehicule par arete sans attendre `stuck_time_s` (compte dans
//!   `rotations_cycle`) ; un vehicule bloque hors anneau attend toujours `stuck_time_s` ;
//! - noeuds traites dans l'ordre des indices ; aretes entrantes d'un noeud dans un ordre
//!   tournant tire au hasard (graine) quand au moins deux sont occupees ;
//! - un vehicule arrive a destination en tete de sa derniere arete (sans feu ni capacite) ;
//! - P4 (diagnostic sous-reseau a frontiere figee, inactif par defaut, `Sim::with_exit_caps`) :
//!   sur une arete de sortie plafonnee, la sortie en fin d'itineraire exige en plus le credit
//!   d'ecoulement de l'arete (feu, capacite) et un credit de frontiere (debit horaire impose) ;
//! - S2 (frontiere figee a bordure observee, inactif par defaut, `Sim::with_exit_signal`) : sur
//!   une arete de sortie marquee, la sortie en fin d'itineraire exige le credit d'ecoulement seul.

use crate::demand::Trip;
use crate::error::{invalid, Result};
use crate::network::{EdgeConsts, Network};
use crate::params::Params;
use crate::routing::Routes;
use crate::signals::SignalTable;
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use std::collections::VecDeque;
use std::time::Instant;

const EPS: f64 = 1e-9;
/// Periode du releve structurel des anneaux de files pleines (s) : diagnostic sans effet sur la
/// dynamique (meme pas que le detecteur du diagnostic V1_diag_blocage v2).
pub const RING_SAMPLE_S: f64 = 60.0;
/// Taille a partir de laquelle un anneau est dit « grand » (diagnostic v2 : >= 10 aretes).
pub const RING_LARGE: usize = 10;

/// Releve des anneaux de files pleines a un instant (diagnostic H1, lecture seule) : aretes
/// (indices denses) de chaque anneau, dans l'ordre de succ.
#[derive(Debug, Clone, PartialEq)]
pub struct RingSample {
    pub t_s: f64,
    pub rings: Vec<Vec<u32>>,
}

/// Donnees d'entree d'une simulation (toutes empruntees).
#[derive(Clone, Copy)]
pub struct Scenario<'a> {
    pub net: &'a Network,
    pub params: &'a Params,
    pub signals: &'a SignalTable,
    pub trips: &'a [Trip],
    pub routes: &'a Routes,
}

/// Fenetre simulee : departs liberes sur [start_s, end_s), puis vidange jusqu'a
/// `end_s + max_drain_s` au plus tant qu'il reste des vehicules.
#[derive(Debug, Clone, Copy)]
pub struct SimConfig {
    pub start_s: f64,
    pub end_s: f64,
    pub max_drain_s: f64,
    /// T2 / P4 (desactive par defaut) : regle de non-blocage de carrefour. Un vehicule ne
    /// s'engage jamais sur une arete de sortie pleine : le passage force de la regle du coince
    /// (surnombre S+1) est supprime ; seule la rotation d'un interblocage circulaire (qui ne
    /// depasse aucun stockage) reste comme dernier recours apres `stuck_time_s`.
    pub no_block_box: bool,
    /// P4-nuit-4 (correctif PROPOSE, desactive par defaut : `NodeRules::OFF` = dynamique
    /// actuelle au bit pres). Regles de priorite au noeud.
    pub node_rules: NodeRules,
}

/// P4-nuit-4 (correctif propose du blocage dynamique, non fusionne ; ADR-011) : regles de
/// priorite au noeud. Les deux sont desactivees par defaut.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct NodeRules {
    /// Les entrees depuis une file d'origine cedent le passage : sur l'arete d'origine `e`, une
    /// place liberee pendant le pas est d'abord reservee aux tetes amont pretes qui ont ete
    /// bloquees par `e` pleine pendant ce pas (un vehicule qui sort d'un lieu non ouvert a la
    /// circulation publique cede le passage, Code de la route art. R415-9). Sans effet sur la
    /// regle du coince.
    pub origin_yield: bool,
    /// Priorite de la branche principale aux fusions : les aretes entrantes d'un noeud sont
    /// servies dans l'ordre decroissant de classe de voie (`highway`), puis de voies, puis
    /// d'indice, au lieu d'un premier servi tire au hasard (aucun tirage aleatoire au noeud).
    pub merge_priority: bool,
}

impl NodeRules {
    /// Dynamique actuelle (defaut).
    pub const OFF: Self = Self {
        origin_yield: false,
        merge_priority: false,
    };

    /// Etiquette de provenance (None si aucune regle active).
    pub fn label(&self) -> Option<String> {
        match (self.origin_yield, self.merge_priority) {
            (false, false) => None,
            (true, false) => Some("origin_yield".into()),
            (false, true) => Some("merge_priority".into()),
            (true, true) => Some("origin_yield+merge_priority".into()),
        }
    }
}

/// Rang de classe de voie pour `NodeRules::merge_priority` (plus grand = prioritaire) ; les
/// bretelles (`_link`) prennent le rang inferieur a leur classe.
pub fn highway_rank(highway: &str) -> u32 {
    let link = highway.ends_with("_link");
    let base: u32 = match highway.trim_end_matches("_link") {
        "motorway" => 12,
        "trunk" => 10,
        "primary" => 8,
        "secondary" => 6,
        "tertiary" => 4,
        "unclassified" | "residential" => 2,
        _ => 0,
    };
    if link {
        base.saturating_sub(1)
    } else {
        base
    }
}

/// P4 (diagnostic sous-reseau a frontiere figee) : plafond horaire de sortie des aretes de
/// frontiere. `rate_vph[e]` : None = arete non plafonnee ; Some(v) = debit maximal (veh/h) de
/// l'heure d'horloge `first_hour + i` pour v[i] ; hors de la plage fournie, pas de plafond de
/// frontiere (credit d'ecoulement seul). Ne s'applique qu'a la sortie en fin d'itineraire.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct ExitCaps {
    pub first_hour: u32,
    pub rate_vph: Vec<Option<Vec<f64>>>,
}

impl ExitCaps {
    /// Debit maximal par seconde de l'arete `e` a l'instant `t` (None : non plafonnee).
    fn rate_vps(&self, e: usize, t: f64) -> Option<f64> {
        let v = self.rate_vph.get(e)?.as_ref()?;
        let h = (t / 3600.0).floor() as i64 - i64::from(self.first_hour);
        let r = usize::try_from(h).ok().and_then(|i| v.get(i))?;
        Some(r / 3600.0)
    }
}

/// Agregats par (arete, heure).
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct EdgeHour {
    /// Vehicules sortis de l'arete (vers l'aval ou arrives).
    pub exits: u32,
    /// Somme des vehicules presents x pas de temps (vehicule-secondes), depassement compris.
    pub veh_time_s: f64,
    /// Part de `veh_time_s` au-dela du stockage (regle du vehicule coince, <= 1 vehicule).
    pub overflow_veh_s: f64,
    /// Temps passe sur l'arete par les vehicules sortis.
    pub time_on_edge_s: f64,
    /// Temps perdu (temps passe - temps a vide) des vehicules sortis.
    pub lost_s: f64,
    /// Occurrences de la regle du vehicule coince.
    pub stuck: u32,
    /// Rotations d'interblocage declenchees par la tete de cette arete alors qu'une tete
    /// intermediaire du cycle etait au rouge ou sans credit.
    pub rotations_au_rouge: u32,
    /// N1 : rotations d'anneau plein declenchees depuis la tete de cette arete par la regle du
    /// cycle bloque (`cycle_stuck_time_s`, avant `stuck_time_s`). Une rotation a la fois « cycle »
    /// et « au rouge » est comptee dans les deux compteurs.
    pub rotations_cycle: u32,
}

/// Diagnostics par heure (sans effet sur la simulation).
#[derive(Debug, Clone, Copy, Default, PartialEq, serde::Serialize)]
pub struct HourDiag {
    /// Vehicules en cours (en route + en file d'origine) au debut de l'heure.
    pub en_cours_debut: u64,
    /// Vehicules injectes pendant l'heure.
    pub departs: u64,
    /// Vehicules distincts ayant subi au moins une fois la regle du coince (passage force ou
    /// rotation) pendant l'heure.
    pub vehicules_coinces: u64,
    /// Releves (toutes les `RING_SAMPLE_S`) effectues dans l'heure.
    pub releves: u32,
    /// Releves ou au moins un anneau de files pleines existe (tout cycle, >= 2 aretes).
    pub releves_anneau: u32,
    /// Releves ou un anneau d'au moins `RING_LARGE` aretes existe.
    pub releves_grand_anneau: u32,
    /// Taille du plus grand anneau releve dans l'heure (aretes).
    pub anneau_max: u32,
    /// G1 (b) : vehicules distincts ayant subi au moins une fois la regle du coince depuis le
    /// debut du run, a la fin de l'heure (cumul).
    pub coinces_cumules: u64,
    /// G1 (b) : vehicules injectes depuis le debut du run, a la fin de l'heure (cumul).
    pub injectes_cumules: u64,
    /// Vehicules injectes et pas encore arrives (en route ou en file d'origine), fin d'heure.
    pub en_cours_fin: u64,
}

/// Profil du pas (mesure du temps mur par phase et compteurs de travail). Temps mur non
/// deterministes : jamais ecrits dans le Parquet, seulement dans le resume JSON.
#[derive(Debug, Clone, Copy, Default, PartialEq, serde::Serialize)]
pub struct StepProfile {
    pub steps: u64,
    /// 1. departs ; 2. credits d'ecoulement ; 3. noeuds (dont rotations) ; 4. files d'origine ;
    /// 5. occupation et releves de temps ; 6. releve des anneaux (toutes les 60 s).
    pub departs_s: f64,
    pub credits_s: f64,
    pub noeuds_s: f64,
    pub origines_s: f64,
    pub occupation_s: f64,
    pub anneaux_s: f64,
    /// Temps mur passe dans `try_rotate` (inclus dans `noeuds_s`).
    pub rotation_s: f64,
    /// Appels a `move_edge` (aretes non vides visitees).
    pub move_edge_calls: u64,
    /// Appels a `try_rotate`, dont reussis, et aretes parcourues par les chaines.
    pub rotate_calls: u64,
    pub rotate_ok: u64,
    pub rotate_chain_edges: u64,
}

/// Temps de parcours observes par pas de `bin_s` (routage adaptatif) : vehicule-secondes
/// presents et sorties par (pas, arete). Pas d'indice b = [ (first_bin + b) x bin_s ; +bin_s ).
#[derive(Debug, Clone)]
pub struct BinStats {
    pub bin_s: f64,
    pub first_bin: usize,
    pub veh_time_s: Vec<Vec<f64>>,
    pub exits: Vec<Vec<u32>>,
}

/// Resultat d'une simulation.
#[derive(Debug, Clone)]
pub struct SimOutput {
    pub seed: u64,
    pub first_hour: u32,
    /// Secondes simulees dans chaque heure.
    pub hour_seconds: Vec<f64>,
    /// stats[heure][arete].
    pub stats: Vec<Vec<EdgeHour>>,
    pub departed: u64,
    pub arrived: u64,
    pub en_cours: u64,
    pub unroutable: u64,
    pub stuck_total: u64,
    /// Rotations d'interblocage au rouge sur le run (0 exige a demande nominale).
    pub rotations_au_rouge: u64,
    /// N1 : rotations d'anneau plein declenchees par la regle du cycle bloque (run entier), dont
    /// celles ou une tete intermediaire etait au rouge (aussi comptees dans `rotations_au_rouge`).
    pub rotations_cycle: u64,
    pub rotations_cycle_au_rouge: u64,
    /// N1 : duree de blocage de l'anneau avant rotation utilisee par le run (s).
    pub cycle_stuck_time_s: f64,
    /// Instant d'arrivee par trajet (NaN si non arrive ou non libere).
    pub trip_arrival_s: Vec<f64>,
    pub end_time_s: f64,
    /// Diagnostics par heure (meme indexation que `stats`).
    pub hours: Vec<HourDiag>,
    /// Instant du premier releve ou un anneau de files pleines existe.
    pub first_ring_s: Option<f64>,
    /// Temps de parcours par pas (seulement si demandes, `Sim::collect_bins`).
    pub bins: Option<BinStats>,
    /// Vehicules distincts passes au moins une fois par la regle du coince (run entier).
    pub stuck_vehicles: u64,
    /// T2 (`no_block_box`) : nombre de (pas, tete de file coincee) ou un passage force vers une
    /// arete de sortie pleine aurait eu lieu en reference et a ete refuse (0 hors T2).
    pub t2_refus: u64,
    /// Mode T2 du run (`SimConfig::no_block_box`).
    pub no_block_box: bool,
    /// Fin de la fenetre de departs (s) : les heures commencant a ou apres sont de la vidange.
    pub window_end_s: f64,
    /// Profil du pas (temps mur, non deterministe).
    pub profile: StepProfile,
    /// Releves (toutes les `RING_SAMPLE_S`) ou au moins un anneau existe, avec ses aretes
    /// (diagnostic H1, sans effet sur la dynamique).
    pub ring_log: Vec<RingSample>,
    /// P4 : (pas, tete prete) ou une sortie de frontiere a attendu son credit (0 hors mode
    /// frontiere figee).
    pub exit_cap_waits: u64,
}

/// P2 (garde-fou) : progression a la fin d'une heure d'horloge simulee (`hour` = heure terminee,
/// 5 = 5:00-6:00). Sans effet sur la dynamique.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct HourTick {
    pub seed: u64,
    pub hour: u32,
    /// Instant simule du releve (s depuis minuit).
    pub t_s: f64,
    /// Heure terminee apres la fin de la fenetre de departs (vidange).
    pub vidange: bool,
    pub departed: u64,
    pub arrived: u64,
    pub stuck_total: u64,
}

/// Etat instantane d'une arete (diagnostic).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EdgeState {
    pub queue: usize,
    pub waiting: usize,
    pub storage: usize,
    pub head_ready: bool,
    pub head_next: Option<usize>,
    pub blocked_since: Option<f64>,
}

#[derive(Debug, Clone, Copy)]
struct Veh {
    trip: u32,
    route: u32,
    pos: u32,
    depart_s: f64,
    enter_s: f64,
    earliest_exit_s: f64,
}

/// Etat de simulation.
pub struct Sim<'a> {
    sc: Scenario<'a>,
    cfg: SimConfig,
    seed: u64,
    dt: f64,
    stuck_time: f64,
    cycle_time: f64,
    consts: EdgeConsts,
    cap_step: Vec<f64>,
    cap_max: Vec<f64>,
    rng: ChaCha8Rng,
    k: u64,
    order: Vec<usize>,
    next: usize,
    vehicles: Vec<Veh>,
    queues: Vec<VecDeque<u32>>,
    waiting: Vec<VecDeque<u32>>,
    in_wait: Vec<bool>,
    wait_list: Vec<usize>,
    acc: Vec<f64>,
    blocked_since: Vec<Option<f64>>,
    stats: Vec<Vec<EdgeHour>>,
    hour_seconds: Vec<f64>,
    first_hour: u32,
    departed: u64,
    arrived: u64,
    unroutable: u64,
    stuck_total: u64,
    rotations_au_rouge: u64,
    rotations_cycle: u64,
    rotations_cycle_au_rouge: u64,
    trip_arrival_s: Vec<f64>,
    veh_stuck_hour: Vec<u32>,
    hours: Vec<HourDiag>,
    ring_every: u64,
    first_ring_s: Option<f64>,
    bins: Option<BinStats>,
    cur_bin: usize,
    ever_stuck: Vec<bool>,
    stuck_vehicles: u64,
    t2_refus: u64,
    profile: StepProfile,
    /// Memoire de travail de `find_cycle` : epoque (pas + modifications de files), marque des
    /// aretes de chaines en echec, marque de parcours, tampon du cycle.
    rot_epoch: u64,
    rot_mark: Vec<u64>,
    rot_walk: u64,
    rot_seen: Vec<u64>,
    rot_cycle: Vec<usize>,
    ring_log: Vec<RingSample>,
    /// P4 : plafonds de frontiere (None hors mode sous-reseau a frontiere figee) et credits.
    exit_caps: Option<ExitCaps>,
    exit_acc: Vec<f64>,
    /// P4 : (pas, tete prete) ou la sortie de frontiere a attendu le credit de frontiere.
    exit_cap_waits: u64,
    /// S2 : aretes de sortie dont la sortie en fin d'itineraire exige le credit d'ecoulement
    /// (vide hors mode frontiere figee a bordure observee : dynamique inchangee).
    exit_signal: Vec<bool>,
    /// P4-nuit-4 (`NodeRules::origin_yield`) : tetes amont pretes bloquees par l'arete pleine
    /// pendant le pas, et aretes touchees (remises a zero apres les entrees d'origine).
    yield_want: Vec<u32>,
    yield_touched: Vec<usize>,
    /// P4-nuit-4 (`NodeRules::merge_priority`) : aretes entrantes de chaque noeud dans l'ordre
    /// de service (vide si la regle est inactive).
    merge_order: Vec<Vec<usize>>,
}

impl<'a> Sim<'a> {
    pub fn new(sc: Scenario<'a>, cfg: SimConfig, seed: u64) -> Result<Self> {
        let n = sc.net.edges.len();
        if sc.routes.trip_route.len() != sc.trips.len() {
            return invalid("itineraires et trajets de tailles differentes");
        }
        if sc.signals.edge_signal.len() != n {
            return invalid("table des feux et reseau de tailles differentes");
        }
        if !(cfg.start_s >= 0.0 && cfg.end_s > cfg.start_s && cfg.max_drain_s >= 0.0) {
            return invalid("fenetre de simulation invalide");
        }
        let dt = sc.params.engine.dt_s;
        let consts = EdgeConsts::new(sc.net, sc.params);
        let cap_step: Vec<f64> = consts.cap_vps.iter().map(|c| c * dt).collect();
        let cap_max = cap_step.iter().map(|c| c.max(1.0)).collect();
        let mut order: Vec<usize> = (0..sc.trips.len())
            .filter(|&i| {
                let d = sc.trips[i].depart_s;
                d >= cfg.start_s && d < cfg.end_s
            })
            .collect();
        order.sort_by(|&a, &b| {
            sc.trips[a]
                .depart_s
                .total_cmp(&sc.trips[b].depart_s)
                .then(a.cmp(&b))
        });
        Ok(Self {
            sc,
            cfg,
            seed,
            dt,
            stuck_time: sc.params.engine.stuck_time_s,
            cycle_time: sc.params.engine.cycle_stuck_time_s(),
            consts,
            cap_step,
            cap_max,
            rng: ChaCha8Rng::seed_from_u64(seed),
            k: 0,
            order,
            next: 0,
            vehicles: Vec::new(),
            queues: vec![VecDeque::new(); n],
            waiting: vec![VecDeque::new(); n],
            in_wait: vec![false; n],
            wait_list: Vec::new(),
            acc: vec![0.0; n],
            blocked_since: vec![None; n],
            stats: Vec::new(),
            hour_seconds: Vec::new(),
            first_hour: (cfg.start_s / 3600.0).floor() as u32,
            departed: 0,
            arrived: 0,
            unroutable: 0,
            stuck_total: 0,
            rotations_au_rouge: 0,
            rotations_cycle: 0,
            rotations_cycle_au_rouge: 0,
            trip_arrival_s: vec![f64::NAN; sc.trips.len()],
            veh_stuck_hour: Vec::new(),
            hours: Vec::new(),
            ring_every: (RING_SAMPLE_S / dt).round().max(1.0) as u64,
            first_ring_s: None,
            bins: None,
            cur_bin: 0,
            ever_stuck: Vec::new(),
            stuck_vehicles: 0,
            t2_refus: 0,
            profile: StepProfile::default(),
            rot_epoch: 1,
            rot_mark: vec![0; n],
            rot_walk: 0,
            rot_seen: vec![0; n],
            rot_cycle: Vec::new(),
            ring_log: Vec::new(),
            exit_caps: None,
            exit_acc: Vec::new(),
            exit_cap_waits: 0,
            exit_signal: Vec::new(),
            yield_want: if cfg.node_rules.origin_yield {
                vec![0; n]
            } else {
                Vec::new()
            },
            yield_touched: Vec::new(),
            merge_order: if cfg.node_rules.merge_priority {
                sc.net
                    .in_edges
                    .iter()
                    .map(|ins| {
                        let mut o = ins.clone();
                        o.sort_by_key(|&e| {
                            let ed = &sc.net.edges[e];
                            (
                                std::cmp::Reverse(highway_rank(&ed.highway)),
                                std::cmp::Reverse(ed.lanes),
                                e,
                            )
                        });
                        o
                    })
                    .collect()
            } else {
                Vec::new()
            },
        })
    }

    /// S2 (frontiere figee a bordure observee) : sur les aretes `mask[e]`, un vehicule en fin
    /// d'itineraire ne sort qu'avec le credit d'ecoulement de l'arete (feu du noeud aval,
    /// capacite), comme s'il franchissait le carrefour aval ; sans plafond venu de l'exterieur.
    /// Sans cet appel, la dynamique est inchangee au bit pres.
    pub fn with_exit_signal(mut self, mask: Vec<bool>) -> Result<Self> {
        if mask.len() != self.sc.net.edges.len() {
            return invalid("masque des sorties et reseau de tailles differentes");
        }
        self.exit_signal = mask;
        Ok(self)
    }

    /// P4 (diagnostic sous-reseau a frontiere figee) : active les plafonds de sortie des aretes
    /// de frontiere. Sans cet appel, la dynamique est inchangee au bit pres.
    pub fn with_exit_caps(mut self, caps: ExitCaps) -> Result<Self> {
        let n = self.sc.net.edges.len();
        if caps.rate_vph.len() != n {
            return invalid("plafonds de frontiere et reseau de tailles differentes");
        }
        let bad = caps
            .rate_vph
            .iter()
            .flatten()
            .flatten()
            .any(|r| !(r.is_finite() && *r >= 0.0));
        if bad {
            return invalid("plafond de frontiere invalide (fini et >= 0 exige)");
        }
        self.exit_acc = vec![0.0; n];
        self.exit_caps = Some(caps);
        Ok(self)
    }

    /// Active le releve des temps de parcours par pas de `bin_s` secondes (routage adaptatif).
    pub fn collect_bins(mut self, bin_s: f64) -> Result<Self> {
        if !(bin_s.is_finite() && bin_s >= self.dt) {
            return invalid("pas des temps de parcours invalide");
        }
        self.bins = Some(BinStats {
            bin_s,
            first_bin: (self.cfg.start_s / bin_s).floor() as usize,
            veh_time_s: Vec::new(),
            exits: Vec::new(),
        });
        Ok(self)
    }

    /// Instant du prochain pas.
    pub fn time(&self) -> f64 {
        self.cfg.start_s + self.k as f64 * self.dt
    }

    /// Vehicules injectes (trajets liberes et routables).
    pub fn departed(&self) -> u64 {
        self.departed
    }

    /// Vehicules arrives.
    pub fn arrived(&self) -> u64 {
        self.arrived
    }

    /// Vehicules en attente d'entree a leur arete d'origine (recompte).
    pub fn count_waiting(&self) -> u64 {
        self.waiting.iter().map(|w| w.len() as u64).sum()
    }

    /// Vehicules presents sur les aretes (recompte).
    pub fn count_on_edges(&self) -> u64 {
        self.queues.iter().map(|q| q.len() as u64).sum()
    }

    /// Occurrences de la regle du vehicule coince.
    pub fn stuck_total(&self) -> u64 {
        self.stuck_total
    }

    /// Etat instantane de chaque arete (diagnostic de blocage, sans effet sur la simulation).
    pub fn edge_states(&self) -> Vec<EdgeState> {
        let t = self.time();
        (0..self.queues.len())
            .map(|e| {
                let head = self.queues[e].front().map(|&v| self.vehicles[v as usize]);
                EdgeState {
                    queue: self.queues[e].len(),
                    waiting: self.waiting[e].len(),
                    storage: self.consts.storage[e],
                    head_ready: head.is_some_and(|v| v.earliest_exit_s < t + self.dt),
                    head_next: head.and_then(|v| {
                        self.sc.routes.paths[v.route as usize]
                            .get(v.pos as usize + 1)
                            .map(|&x| x as usize)
                    }),
                    blocked_since: self.blocked_since[e],
                }
            })
            .collect()
    }

    /// Controle d'invariants (tests) : chaque vehicule d'une file est sur l'arete
    /// `itineraire[pos]`, apparait une seule fois (files et files d'origine), et un vehicule en
    /// file d'origine est a la position 0 de son arete d'origine. Renvoie le depassement maximal
    /// du stockage (vehicules).
    pub fn check_invariants(&self) -> std::result::Result<usize, String> {
        let mut seen = vec![false; self.vehicles.len()];
        let mut over = 0usize;
        for (e, q) in self.queues.iter().enumerate() {
            over = over.max(q.len().saturating_sub(self.consts.storage[e]));
            for &v in q {
                let vh = &self.vehicles[v as usize];
                if std::mem::replace(&mut seen[v as usize], true) {
                    return Err(format!("vehicule {v} en double"));
                }
                let path = &self.sc.routes.paths[vh.route as usize];
                if path.get(vh.pos as usize).copied() != Some(e as u32) {
                    return Err(format!(
                        "vehicule {v} sur l'arete {e} mais itineraire[{}] = {:?}",
                        vh.pos,
                        path.get(vh.pos as usize)
                    ));
                }
            }
        }
        for (e, q) in self.waiting.iter().enumerate() {
            for &v in q {
                let vh = &self.vehicles[v as usize];
                if std::mem::replace(&mut seen[v as usize], true) {
                    return Err(format!("vehicule {v} en double (file d'origine)"));
                }
                if vh.pos != 0 || self.sc.trips[vh.trip as usize].origin != e {
                    return Err(format!("vehicule {v} incoherent en file d'origine {e}"));
                }
            }
        }
        Ok(over)
    }

    fn hour_index(&mut self, t: f64) -> usize {
        let h = ((t / 3600.0).floor() as u32).saturating_sub(self.first_hour) as usize;
        while self.stats.len() <= h {
            self.stats
                .push(vec![EdgeHour::default(); self.sc.net.edges.len()]);
            self.hour_seconds.push(0.0);
            self.hours.push(HourDiag {
                en_cours_debut: self.departed - self.arrived,
                ..HourDiag::default()
            });
        }
        h
    }

    fn bin_index(&mut self, t: f64) -> usize {
        let n = self.sc.net.edges.len();
        let Some(b) = self.bins.as_mut() else {
            return 0;
        };
        let i = ((t / b.bin_s).floor() as usize).saturating_sub(b.first_bin);
        while b.veh_time_s.len() <= i {
            b.veh_time_s.push(vec![0.0; n]);
            b.exits.push(vec![0; n]);
        }
        i
    }

    fn record_exit(&mut self, e: usize) {
        let bi = self.cur_bin;
        if let Some(b) = self.bins.as_mut() {
            b.exits[bi][e] += 1;
        }
    }

    fn mark_stuck(&mut self, v: u32, h: usize) {
        // Vehicules places a la main (tests unitaires) : pas d'entree, pas de comptage.
        let Some(s) = self.veh_stuck_hour.get_mut(v as usize) else {
            return;
        };
        if *s != h as u32 {
            *s = h as u32;
            if let Some(d) = self.hours.get_mut(h) {
                d.vehicules_coinces += 1;
            }
        }
        if let Some(x) = self.ever_stuck.get_mut(v as usize) {
            if !std::mem::replace(x, true) {
                self.stuck_vehicles += 1;
            }
        }
    }

    /// Anneaux de files pleines : succ(e) = arete suivante de la tete de e si elle est pleine
    /// (file >= stockage) ; chaque cycle du graphe fonctionnel succ est un anneau. Renvoie les
    /// tailles des cycles (diagnostic, lecture seule).
    pub fn ring_sizes(&self) -> Vec<usize> {
        self.rings().iter().map(Vec::len).collect()
    }

    /// Anneaux de files pleines (aretes de chaque cycle, dans l'ordre de succ), diagnostic.
    pub fn rings(&self) -> Vec<Vec<usize>> {
        let n = self.queues.len();
        let succ: Vec<Option<usize>> = (0..n)
            .map(|e| {
                let &v = self.queues[e].front()?;
                let veh = &self.vehicles[v as usize];
                let nx =
                    *self.sc.routes.paths[veh.route as usize].get(veh.pos as usize + 1)? as usize;
                (self.queues[nx].len() >= self.consts.storage[nx]).then_some(nx)
            })
            .collect();
        // 0 = non visite, 1 = sur le chemin courant, 2 = traite.
        let mut state = vec![0u8; n];
        let mut sizes = Vec::new();
        let mut path = Vec::new();
        for s0 in 0..n {
            if state[s0] != 0 {
                continue;
            }
            path.clear();
            let mut c = s0;
            loop {
                state[c] = 1;
                path.push(c);
                match succ[c] {
                    Some(nx) if state[nx] == 0 => c = nx,
                    Some(nx) if state[nx] == 1 => {
                        let pos = path.iter().rposition(|&x| x == nx).unwrap_or(0);
                        sizes.push(path[pos..].to_vec());
                        break;
                    }
                    _ => break,
                }
            }
            for &x in &path {
                state[x] = 2;
            }
        }
        sizes
    }

    /// Avance d'un pas de temps.
    pub fn step(&mut self) {
        let sc = self.sc;
        let dt = self.dt;
        let t = self.time();
        let h = self.hour_index(t);
        self.cur_bin = self.bin_index(t);
        self.rot_epoch += 1;
        let mut clock = Instant::now();
        let mut lap = |acc: &mut f64| {
            let now = Instant::now();
            *acc += (now - clock).as_secs_f64();
            clock = now;
        };

        // 1. Departs du pas -> files d'attente d'origine.
        while self.next < self.order.len() && sc.trips[self.order[self.next]].depart_s < t + dt {
            let ti = self.order[self.next];
            self.next += 1;
            let trip = sc.trips[ti];
            match sc.routes.trip_route[ti] {
                None => self.unroutable += 1,
                Some(r) => {
                    let vid = self.vehicles.len() as u32;
                    self.vehicles.push(Veh {
                        trip: ti as u32,
                        route: r,
                        pos: 0,
                        depart_s: trip.depart_s,
                        enter_s: f64::NAN,
                        earliest_exit_s: f64::INFINITY,
                    });
                    self.veh_stuck_hour.resize(self.vehicles.len(), u32::MAX);
                    self.ever_stuck.resize(self.vehicles.len(), false);
                    self.hours[h].departs += 1;
                    self.waiting[trip.origin].push_back(vid);
                    if !self.in_wait[trip.origin] {
                        self.in_wait[trip.origin] = true;
                        self.wait_list.push(trip.origin);
                    }
                    self.departed += 1;
                }
            }
        }

        lap(&mut self.profile.departs_s);

        // 2. Accumulateurs d'ecoulement : credit = capacite x part de vert effectif du pas ;
        //    au rouge, seul le reliquat fractionnaire est conserve (capacite moyenne = s x g).
        //    Plafond : max(credit du pas, 1) si la tete n'est pas prete (pas de credit stocke a
        //    vide) ; +1 si elle est prete, pour ne pas ecraser le reliquat reporte.
        for (e, a) in self.acc.iter_mut().enumerate() {
            let f = sc.signals.green_fraction(e, t, dt);
            if f > 0.0 {
                let ready = self.queues[e]
                    .front()
                    .is_some_and(|&v| self.vehicles[v as usize].earliest_exit_s < t + dt);
                let cap = self.cap_max[e] + if ready { 1.0 } else { 0.0 };
                *a = (*a + self.cap_step[e] * f).min(cap);
            } else {
                *a = a.fract();
            }
        }
        // P4 : credits de frontiere (debit horaire impose ; au plus max(credit du pas, 1)).
        if let Some(caps) = &self.exit_caps {
            for (e, x) in self.exit_acc.iter_mut().enumerate() {
                if let Some(r) = caps.rate_vps(e, t) {
                    let step = r * dt;
                    *x = (*x + step).min(step.max(1.0));
                }
            }
        }

        lap(&mut self.profile.credits_s);

        // 3. Noeuds.
        if self.cfg.node_rules.merge_priority {
            // P4-nuit-4 : ordre de service fixe (branche principale d'abord), sans tirage.
            let order = std::mem::take(&mut self.merge_order);
            for ins in &order {
                for &e in ins {
                    if !self.queues[e].is_empty() {
                        self.profile.move_edge_calls += 1;
                        self.move_edge(e, t, h);
                    }
                }
            }
            self.merge_order = order;
        }
        for ins in &sc.net.in_edges {
            if self.cfg.node_rules.merge_priority {
                break;
            }
            let k = ins.len();
            if k == 0 {
                continue;
            }
            let busy = ins.iter().filter(|&&e| !self.queues[e].is_empty()).count();
            if busy == 0 {
                continue;
            }
            let start = if busy > 1 {
                self.rng.random_range(0..k)
            } else {
                0
            };
            for j in 0..k {
                let e = ins[(start + j) % k];
                if !self.queues[e].is_empty() {
                    self.profile.move_edge_calls += 1;
                    self.move_edge(e, t, h);
                }
            }
        }

        lap(&mut self.profile.noeuds_s);

        // 4. Entrees depuis les files d'origine.
        let mut i = 0;
        while i < self.wait_list.len() {
            let e = self.wait_list[i];
            // P4-nuit-4 (`origin_yield`) : places reservees aux tetes amont bloquees du pas.
            let reserved = self.yield_want.get(e).map_or(0, |&w| w as usize);
            while let Some(&v) = self.waiting[e].front() {
                if self.queues[e].len() + reserved >= self.consts.storage[e] {
                    break;
                }
                self.waiting[e].pop_front();
                let veh = &mut self.vehicles[v as usize];
                let enter = veh.depart_s.max(t);
                veh.enter_s = enter;
                veh.earliest_exit_s = enter + self.consts.free_tt[e];
                self.queues[e].push_back(v);
                self.rot_epoch += 1;
            }
            if self.waiting[e].is_empty() {
                self.in_wait[e] = false;
                self.wait_list.swap_remove(i);
            } else {
                i += 1;
            }
        }

        for e in self.yield_touched.drain(..) {
            self.yield_want[e] = 0;
        }
        lap(&mut self.profile.origines_s);

        // 5. Occupation (vehicule-secondes).
        for ((s, q), &st) in self.stats[h]
            .iter_mut()
            .zip(&self.queues)
            .zip(&self.consts.storage)
        {
            let n = q.len();
            s.veh_time_s += n as f64 * dt;
            s.overflow_veh_s += n.saturating_sub(st) as f64 * dt;
        }
        if let Some(b) = self.bins.as_mut() {
            for (x, q) in b.veh_time_s[self.cur_bin].iter_mut().zip(&self.queues) {
                *x += q.len() as f64 * dt;
            }
        }
        self.hour_seconds[h] += dt;
        lap(&mut self.profile.occupation_s);
        if self.k.is_multiple_of(self.ring_every) {
            let rings = self.rings();
            let d = &mut self.hours[h];
            d.releves += 1;
            if let Some(m) = rings.iter().map(Vec::len).max() {
                d.releves_anneau += 1;
                d.anneau_max = d.anneau_max.max(m as u32);
                if m >= RING_LARGE {
                    d.releves_grand_anneau += 1;
                }
                if self.first_ring_s.is_none() {
                    self.first_ring_s = Some(t);
                }
                self.ring_log.push(RingSample {
                    t_s: t,
                    rings: rings
                        .iter()
                        .map(|r| r.iter().map(|&e| e as u32).collect())
                        .collect(),
                });
            }
            lap(&mut self.profile.anneaux_s);
        }
        let d = &mut self.hours[h];
        d.coinces_cumules = self.stuck_vehicles;
        d.injectes_cumules = self.departed;
        // Saturee : les tests unitaires placent des vehicules sans injection (`place`).
        d.en_cours_fin = self.departed.saturating_sub(self.arrived);
        self.profile.steps += 1;
        self.k += 1;
    }

    fn move_edge(&mut self, e: usize, t: f64, h: usize) {
        let sc = self.sc;
        let dt = self.dt;
        let lanes = sc.net.edges[e].lanes as usize;
        // i = position examinee ; blocked = vehicules prets mais bloques par un aval plein, chacun
        // immobilisant une voie. La file entiere est bloquee quand toutes les voies le sont.
        let mut i = 0;
        let mut blocked = 0;
        while blocked < lanes {
            let Some(&v) = self.queues[e].get(i) else {
                break;
            };
            let veh = self.vehicles[v as usize];
            if veh.earliest_exit_s >= t + dt {
                break;
            }
            let exit_t = veh.earliest_exit_s.max(t);
            let path = &sc.routes.paths[veh.route as usize];
            let last = veh.pos as usize + 1 == path.len();
            // P4 : sortie de frontiere plafonnee (None hors mode frontiere figee : inchange).
            let frontier = if last {
                self.exit_caps.as_ref().and_then(|c| c.rate_vps(e, t))
            } else {
                None
            };
            let signal_exit = last && self.exit_signal.get(e).copied().unwrap_or(false);
            // S2 : sortie au credit d'ecoulement seul (feu aval, capacite), sans plafond.
            if (frontier.is_some() || signal_exit) && self.acc[e] < 1.0 - EPS {
                break;
            }
            if frontier.is_some() && self.exit_acc[e] < 1.0 - EPS {
                self.exit_cap_waits += 1;
                break;
            }
            let mut forced = false;
            let mut nxt = usize::MAX;
            if !last {
                if self.acc[e] < 1.0 - EPS {
                    break;
                }
                nxt = path[veh.pos as usize + 1] as usize;
                let len_next = self.queues[nxt].len();
                let storage_next = self.consts.storage[nxt];
                if len_next >= storage_next {
                    // Regle du vehicule coince : seulement pour la tete, et l'aval ne depasse
                    // jamais son stockage de plus d'un vehicule.
                    let blocked_for = match self.blocked_since[e] {
                        Some(t0) if i == 0 => t - t0,
                        _ => f64::NEG_INFINITY,
                    };
                    let stuck = blocked_for >= self.stuck_time - EPS;
                    // N1 : avant `stuck_time`, seule la rotation d'un anneau plein dont toutes
                    // les tetes sont bloquees depuis `cycle_time` (verifie par `try_rotate`).
                    let cycle = !stuck && blocked_for >= self.cycle_time - EPS;
                    let would_force = stuck && len_next == storage_next;
                    if would_force && self.cfg.no_block_box {
                        self.t2_refus += 1;
                    }
                    if would_force && !self.cfg.no_block_box {
                        forced = true;
                    } else if (stuck || cycle) && self.try_rotate_timed(e, t, h, cycle) {
                        continue;
                    } else {
                        if self.cfg.node_rules.origin_yield {
                            if self.yield_want[nxt] == 0 {
                                self.yield_touched.push(nxt);
                            }
                            self.yield_want[nxt] += 1;
                        }
                        if i == 0 && self.blocked_since[e].is_none() {
                            self.blocked_since[e] = Some(t);
                        }
                        blocked += 1;
                        i += 1;
                        continue;
                    }
                }
            }
            self.queues[e].remove(i);
            self.rot_epoch += 1;
            if i == 0 {
                self.blocked_since[e] = None;
            }
            let s = &mut self.stats[h][e];
            let on_edge = exit_t - veh.enter_s;
            s.exits += 1;
            s.time_on_edge_s += on_edge;
            s.lost_s += (on_edge - self.consts.free_tt[e]).max(0.0);
            if forced {
                s.stuck += 1;
                self.stuck_total += 1;
                self.mark_stuck(v, h);
            }
            self.record_exit(e);
            if last {
                if frontier.is_some() || signal_exit {
                    self.acc[e] -= 1.0;
                }
                if frontier.is_some() {
                    self.exit_acc[e] -= 1.0;
                }
                self.trip_arrival_s[veh.trip as usize] = exit_t;
                self.arrived += 1;
            } else {
                self.acc[e] -= 1.0;
                let vm = &mut self.vehicles[v as usize];
                vm.pos += 1;
                vm.enter_s = exit_t;
                vm.earliest_exit_s = exit_t + self.consts.free_tt[nxt];
                self.queues[nxt].push_back(v);
            }
        }
    }

    fn try_rotate_timed(&mut self, e: usize, t: f64, h: usize, by_cycle: bool) -> bool {
        let c = Instant::now();
        let ok = self.try_rotate(e, t, h, by_cycle);
        self.profile.rotation_s += c.elapsed().as_secs_f64();
        self.profile.rotate_calls += 1;
        self.profile.rotate_ok += u64::from(ok);
        ok
    }

    /// Interblocage circulaire : la tete de `e` (coincee) attend une arete pleine dont la tete
    /// attend une arete pleine, etc., jusqu'a revenir a `e`. Les tetes du cycle avancent alors
    /// simultanement d'une arete : chaque arete perd et gagne un vehicule, le stockage n'est
    /// jamais depasse. Chaque deplacement compte comme une occurrence de la regle du coince.
    /// Si une tete intermediaire n'a pas de credit (rouge), la rotation a lieu quand meme et est
    /// comptee dans `rotations_au_rouge` (arete `e`, heure, run) : l'exiger strictement ramene des
    /// interblocages non resolus en surcharge (DEC-log V1.5, 3e passage).
    ///
    /// `by_cycle` (N1) : appel avant `stuck_time` ; la rotation n'a lieu que si toutes les tetes
    /// du cycle sont bloquees depuis au moins `cycle_time`, et elle est comptee dans
    /// `rotations_cycle`. Le cycle est d'abord cherche en entier (structure seule), puis la
    /// condition de duree est appliquee : la memoire des chaines en echec reste exacte (un cycle
    /// refuse pour la duree est marque ; depuis une arete hors du cycle, la chaine qui l'atteint
    /// en fait le tour sans revenir a son origine, donc echoue aussi).
    fn try_rotate(&mut self, e: usize, t: f64, h: usize, by_cycle: bool) -> bool {
        // Un cycle revient a `e` par une arete pleine : si `e` n'est pas pleine, la chaine ne
        // peut qu'echouer (raccourci exact, sans effet sur la dynamique).
        if self.queues[e].len() < self.consts.storage[e] {
            return false;
        }
        // N1 : l'arete suivante de la tete de `e` serait dans le cycle ; si sa tete n'est pas
        // bloquee depuis `cycle_time`, la rotation de cycle est exclue (condition necessaire,
        // raccourci exact, aucune marque posee).
        if by_cycle {
            let next = self.queues[e].front().and_then(|&v| {
                let veh = &self.vehicles[v as usize];
                self.sc.routes.paths[veh.route as usize]
                    .get(veh.pos as usize + 1)
                    .map(|&x| x as usize)
            });
            let ct = self.cycle_time;
            let ok = next
                .is_some_and(|n| matches!(self.blocked_since[n], Some(t0) if t - t0 >= ct - EPS));
            if !ok {
                return false;
            }
        }
        let mut cycle = std::mem::take(&mut self.rot_cycle);
        let mut found = self.find_cycle(e, t, &mut cycle);
        if by_cycle && found.is_some() {
            let ct = self.cycle_time;
            let all_blocked = cycle
                .iter()
                .all(|&c| matches!(self.blocked_since[c], Some(t0) if t - t0 >= ct - EPS));
            if !all_blocked {
                found = None;
            }
        }
        let ok = match found {
            Some(au_rouge) => {
                if by_cycle {
                    self.stats[h][e].rotations_cycle += 1;
                    self.rotations_cycle += 1;
                    self.rotations_cycle_au_rouge += u64::from(au_rouge);
                }
                self.rotate_cycle(e, &cycle, t, h, au_rouge);
                true
            }
            None => {
                // Chaine en echec : memorisee pour l'epoque courante (voir `find_cycle`).
                for &c in &cycle {
                    self.rot_mark[c] = self.rot_epoch;
                }
                false
            }
        };
        self.rot_cycle = cycle;
        ok
    }

    /// Parcourt la chaine des tetes de file depuis `e` (aretes pleines). Renvoie Some(au_rouge)
    /// si elle revient a `e` (cycle dans `cycle`), None sinon (`cycle` = aretes parcourues).
    ///
    /// Acceleration exacte (P1-G, profil du pas sous blocage) : la chaine d'une arete ne depend
    /// que de l'etat des files et de l'instant ; `rot_epoch` change a chaque pas et a chaque
    /// modification d'une file. Une arete marquee a l'epoque courante a ete parcourue par une
    /// chaine en echec ; depuis une arete `e` non marquee, atteindre une arete marquee implique
    /// que la suite de la chaine (identique, toutes aretes marquees) ne contient pas `e` : echec,
    /// sans la reparcourir. Depuis une arete marquee, parcours complet (elle peut etre sur un
    /// cycle qui ne contenait pas l'origine du parcours precedent).
    fn find_cycle(&mut self, e: usize, t: f64, cycle: &mut Vec<usize>) -> Option<bool> {
        let sc = self.sc;
        let dt = self.dt;
        let memo = self.rot_mark[e] != self.rot_epoch;
        self.rot_walk += 1;
        let walk = self.rot_walk;
        cycle.clear();
        cycle.push(e);
        self.rot_seen[e] = walk;
        let mut c = e;
        let mut au_rouge = false;
        loop {
            self.profile.rotate_chain_edges += 1;
            let &v = self.queues[c].front()?;
            let veh = self.vehicles[v as usize];
            if veh.earliest_exit_s >= t + dt {
                return None;
            }
            let n = *sc.routes.paths[veh.route as usize].get(veh.pos as usize + 1)? as usize;
            // Feu et credit : une tete intermediaire sans credit (rouge, ou vert deja consomme ;
            // au rouge le credit est ramene a sa partie fractionnaire < 1) sort quand meme, mais
            // la rotation est etiquetee « au rouge ». Pour `e`, verifie par `move_edge`.
            au_rouge |= c != e && self.acc[c] < 1.0 - EPS;
            if self.queues[n].len() < self.consts.storage[n] {
                return None;
            }
            if n == e {
                return Some(au_rouge);
            }
            if self.rot_seen[n] == walk || (memo && self.rot_mark[n] == self.rot_epoch) {
                return None;
            }
            self.rot_seen[n] = walk;
            cycle.push(n);
            c = n;
        }
    }

    /// Avance simultanement d'une arete la tete de chaque arete du cycle.
    fn rotate_cycle(&mut self, e: usize, cycle: &[usize], t: f64, h: usize, au_rouge: bool) {
        self.rot_epoch += 1;
        let heads: Vec<u32> = cycle
            .iter()
            .filter_map(|&c| self.queues[c].pop_front())
            .collect();
        for (j, (&c, &v)) in cycle.iter().zip(&heads).enumerate() {
            let nxt = cycle[(j + 1) % cycle.len()];
            let veh = self.vehicles[v as usize];
            let exit_t = veh.earliest_exit_s.max(t);
            let s = &mut self.stats[h][c];
            let on_edge = exit_t - veh.enter_s;
            s.exits += 1;
            s.time_on_edge_s += on_edge;
            s.lost_s += (on_edge - self.consts.free_tt[c]).max(0.0);
            s.stuck += 1;
            self.stuck_total += 1;
            self.mark_stuck(v, h);
            self.record_exit(c);
            self.blocked_since[c] = None;
            self.acc[c] = (self.acc[c] - 1.0).max(0.0);
            let vm = &mut self.vehicles[v as usize];
            vm.pos += 1;
            vm.enter_s = exit_t;
            vm.earliest_exit_s = exit_t + self.consts.free_tt[nxt];
            self.queues[nxt].push_back(v);
        }
        if au_rouge {
            self.stats[h][e].rotations_au_rouge += 1;
            self.rotations_au_rouge += 1;
        }
    }

    /// Simule jusqu'a la fin de la fenetre puis vidange.
    pub fn run(self) -> SimOutput {
        self.run_with(|_| {})
    }

    /// P2 (garde-fou) : comme `run`, et appelle `on_hour` a chaque heure d'horloge simulee
    /// terminee. L'observateur ne recoit qu'une copie de compteurs : il ne lit ni ne modifie
    /// l'etat de simulation (aucun tirage, aucune file), donc les sorties sont identiques a
    /// `run` au bit pres.
    pub fn run_with(mut self, mut on_hour: impl FnMut(HourTick)) -> SimOutput {
        let clock_hour = |t: f64| (t / 3600.0).floor() as u32;
        let mut hour = clock_hour(self.time());
        let mut step_and_tick = |s: &mut Self| {
            s.step();
            let h = clock_hour(s.time());
            if h != hour {
                on_hour(s.tick(hour));
                hour = h;
            }
        };
        while self.time() < self.cfg.end_s - EPS {
            step_and_tick(&mut self);
        }
        let drain_end = self.cfg.end_s + self.cfg.max_drain_s;
        while self.departed > self.arrived && self.time() < drain_end - EPS {
            step_and_tick(&mut self);
        }
        self.finish()
    }

    /// Compteurs de progression (lecture seule).
    fn tick(&self, hour: u32) -> HourTick {
        HourTick {
            seed: self.seed,
            hour,
            t_s: self.time(),
            vidange: self.time() > self.cfg.end_s + EPS,
            departed: self.departed,
            arrived: self.arrived,
            stuck_total: self.stuck_total,
        }
    }

    /// Fige les resultats.
    pub fn finish(self) -> SimOutput {
        SimOutput {
            seed: self.seed,
            first_hour: self.first_hour,
            hour_seconds: self.hour_seconds,
            stats: self.stats,
            departed: self.departed,
            arrived: self.arrived,
            en_cours: self.departed - self.arrived,
            unroutable: self.unroutable,
            stuck_total: self.stuck_total,
            rotations_au_rouge: self.rotations_au_rouge,
            rotations_cycle: self.rotations_cycle,
            rotations_cycle_au_rouge: self.rotations_cycle_au_rouge,
            cycle_stuck_time_s: self.cycle_time,
            trip_arrival_s: self.trip_arrival_s,
            end_time_s: self.cfg.start_s + self.k as f64 * self.dt,
            hours: self.hours,
            first_ring_s: self.first_ring_s,
            bins: self.bins,
            stuck_vehicles: self.stuck_vehicles,
            t2_refus: self.t2_refus,
            no_block_box: self.cfg.no_block_box,
            window_end_s: self.cfg.end_s,
            profile: self.profile,
            ring_log: self.ring_log,
            exit_cap_waits: self.exit_cap_waits,
        }
    }
}

/// Simule une graine.
pub fn run_one(sc: Scenario<'_>, cfg: SimConfig, seed: u64) -> Result<SimOutput> {
    Ok(Sim::new(sc, cfg, seed)?.run())
}

/// Simule plusieurs graines en parallele (rayon) ; resultats dans l'ordre des graines.
pub fn run_seeds(sc: Scenario<'_>, cfg: SimConfig, seeds: &[u64]) -> Result<Vec<SimOutput>> {
    seeds.par_iter().map(|&s| run_one(sc, cfg, s)).collect()
}

/// Replications independantes en parallele (rayon), une par graine, resultats dans l'ordre des
/// graines. `f` construit tout ce qui depend de la graine (demande, itineraires, simulation).
pub fn par_replications<T: Send>(
    seeds: &[u64],
    f: impl Fn(u64) -> Result<T> + Sync + Send,
) -> Result<Vec<T>> {
    seeds.par_iter().map(|&s| f(s)).collect()
}

/// Nombre de fils du pool rayon global (information de mesure, sans effet sur les resultats).
pub fn worker_threads() -> usize {
    rayon::current_num_threads()
}

#[cfg(test)]
mod tests {
    //! Tests directs de la rotation d'interblocage (`try_rotate`), sur un etat construit a la
    //! main : positions exactes apres rotation, refus quand une arete du cycle n'est pas pleine
    //! ou quand la chaine boucle sans revenir a `e`, et etiquetage « au rouge ».
    use super::*;
    use crate::network::Edge;

    fn params() -> Params {
        Params::from_json_str(include_str!("../tests/data/params_v1.json")).unwrap()
    }

    /// Aretes (from, to, longueur en m), 1 voie, 50 km/h, sans feu.
    fn net(nodes: usize, e: &[(usize, usize, f64)]) -> Network {
        let edges = e
            .iter()
            .enumerate()
            .map(|(i, &(from, to, length_m))| Edge {
                id: i as i32,
                from,
                to,
                length_m,
                lanes: 1,
                free_speed_mps: 50.0 / 3.6,
                highway: "test".into(),
                capacity_factor: 1.0,
            })
            .collect();
        let xy = (0..nodes).map(|i| (i as f64 * 10.0, 0.0)).collect();
        Network::new((0..nodes as i64).collect(), xy, vec![false; nodes], edges).unwrap()
    }

    /// Place a la main des vehicules prets (itineraire, position) sur les aretes.
    fn place(sim: &mut Sim<'_>, cars: &[(u32, u32)]) {
        for (k, &(route, pos)) in cars.iter().enumerate() {
            let e = sim.sc.routes.paths[route as usize][pos as usize] as usize;
            sim.vehicles.push(Veh {
                trip: k as u32,
                route,
                pos,
                depart_s: 0.0,
                enter_s: 0.0,
                earliest_exit_s: 0.0,
            });
            sim.queues[e].push_back(k as u32);
        }
    }

    fn queues(sim: &Sim<'_>) -> Vec<Vec<u32>> {
        sim.queues
            .iter()
            .map(|q| q.iter().copied().collect())
            .collect()
    }

    fn trips(n: usize) -> Vec<Trip> {
        (0..n)
            .map(|_| Trip {
                origin: 0,
                dest: 0,
                depart_s: 1.0e6,
            })
            .collect()
    }

    const CFG: SimConfig = SimConfig {
        start_s: 0.0,
        end_s: 3600.0,
        max_drain_s: 0.0,
        no_block_box: false,
        node_rules: NodeRules::OFF,
    };

    /// P4-nuit-4 : ligne e0 -> e1 -> e2 ; e1 (stockage 1) est l'arete d'origine d'un trajet qui
    /// part a t = 0. La tete v0 de e0 est bloquee par e1 pleine (v1) ; v1 sort pendant le meme
    /// passage des noeuds. Renvoie (file de e0, file de e1, file d'origine de e1) apres deux pas.
    fn ligne_origine(rules: NodeRules) -> (Vec<u32>, Vec<u32>, Vec<u32>) {
        let p = params();
        let mut n = net(4, &[(0, 1, 7.5), (1, 2, 7.5), (2, 3, 100.0)]);
        // Parcours de e1 plus long qu'un pas : aucun vehicule ne la traverse dans le pas ou il
        // y entre.
        n.edges[1].free_speed_mps = 2.0;
        let sig = SignalTable::none(3);
        let mut tr = trips(3);
        tr[2] = Trip {
            origin: 1,
            dest: 2,
            depart_s: 0.0,
        };
        let routes = Routes {
            paths: vec![vec![0, 1, 2], vec![1, 2]],
            trip_route: vec![Some(0), Some(1), Some(1)],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let cfg = SimConfig {
            node_rules: rules,
            ..CFG
        };
        let mut sim = Sim::new(sc, cfg, 1).unwrap();
        assert_eq!(sim.consts.storage[1], 1);
        place(&mut sim, &[(0, 0), (1, 0)]);
        sim.acc = vec![1.0; 3];
        sim.step();
        sim.step();
        assert!(sim.check_invariants().is_ok());
        assert_eq!(sim.departed(), 1);
        (
            sim.queues[0].iter().copied().collect(),
            sim.queues[1].iter().copied().collect(),
            sim.waiting[1].iter().copied().collect(),
        )
    }

    #[test]
    fn p4n4_origine_prend_la_place_liberee_sans_regle() {
        // Dynamique actuelle : le vehicule d'origine (v2) prend la place liberee par v1 ; la
        // tete amont v0 reste bloquee sur e0.
        assert_eq!(ligne_origine(NodeRules::OFF), (vec![0], vec![2], vec![]));
    }

    #[test]
    fn p4n4_origin_yield_reserve_la_place_a_la_tete_amont() {
        let r = NodeRules {
            origin_yield: true,
            ..NodeRules::OFF
        };
        // La tete amont bloquee (v0) passe d'abord ; v2 attend dans sa file d'origine.
        assert_eq!(ligne_origine(r), (vec![], vec![0], vec![2]));
    }

    /// P4-nuit-4 : fusion de e0 (`primary`) et e1 (`residential`) vers e2 (stockage 1, vide) ;
    /// une tete prete sur chaque branche. Renvoie la file de e2 apres un pas.
    fn fusion(rules: NodeRules, seed: u64) -> Vec<u32> {
        let p = params();
        let mut n = net(4, &[(0, 2, 100.0), (1, 2, 100.0), (2, 3, 7.5)]);
        n.edges[0].highway = "primary".into();
        n.edges[1].highway = "residential".into();
        n.edges[2].free_speed_mps = 2.0;
        let sig = SignalTable::none(3);
        let tr = trips(2);
        let routes = Routes {
            paths: vec![vec![1, 2], vec![0, 2]],
            trip_route: vec![Some(0), Some(1)],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let cfg = SimConfig {
            node_rules: rules,
            ..CFG
        };
        let mut sim = Sim::new(sc, cfg, seed).unwrap();
        // v0 sur e1 (residential), v1 sur e0 (primary).
        place(&mut sim, &[(0, 0), (1, 0)]);
        sim.acc = vec![1.0; 3];
        sim.step();
        sim.queues[2].iter().copied().collect()
    }

    #[test]
    fn p4n4_merge_priority_sert_la_branche_principale() {
        let r = NodeRules {
            merge_priority: true,
            ..NodeRules::OFF
        };
        let mut sans = std::collections::BTreeSet::new();
        for seed in 1..=20 {
            assert_eq!(fusion(r, seed), vec![1], "graine {seed}");
            sans.insert(fusion(NodeRules::OFF, seed));
        }
        // Sans la regle, le premier servi est tire au hasard : les deux issues apparaissent.
        assert_eq!(sans.len(), 2, "{sans:?}");
        assert!(highway_rank("primary") > highway_rank("primary_link"));
        assert!(highway_rank("motorway_link") > highway_rank("primary"));
        assert_eq!(NodeRules::OFF.label(), None);
    }

    #[test]
    fn rotation_avance_chaque_tete_d_une_arete() {
        // Anneau 0 -> 1 -> 2 -> 0 (aretes e0, e1, e2), stockage 1 (7,5 m), e1 en surnombre.
        let p = params();
        let n = net(3, &[(0, 1, 7.5), (1, 2, 7.5), (2, 0, 7.5)]);
        let sig = SignalTable::none(3);
        let tr = trips(4);
        let routes = Routes {
            paths: vec![vec![0, 1, 2], vec![1, 2, 0], vec![2, 0, 1]],
            trip_route: vec![Some(0); 4],
        };
        for credit_e1 in [1.0, 0.0] {
            let sc = Scenario {
                net: &n,
                params: &p,
                signals: &sig,
                trips: &tr,
                routes: &routes,
            };
            let mut sim = Sim::new(sc, CFG, 1).unwrap();
            assert_eq!(sim.consts.storage, vec![1, 1, 1]);
            // v0 sur e0 ; v1 puis v3 sur e1 (surnombre) ; v2 sur e2.
            place(&mut sim, &[(0, 0), (1, 0), (2, 0), (1, 0)]);
            sim.acc = vec![1.0, credit_e1, 1.0];
            let h = sim.hour_index(10.0);
            assert!(sim.try_rotate(0, 10.0, h, false));
            // v0 -> e1 (derriere v3), v1 -> e2, v2 -> e0.
            assert_eq!(queues(&sim), vec![vec![2], vec![3, 0], vec![1]]);
            assert_eq!(sim.vehicles[0].pos, 1);
            assert_eq!(sim.vehicles[1].pos, 1);
            assert_eq!(sim.vehicles[2].pos, 1);
            assert_eq!(sim.vehicles[3].pos, 0);
            assert_eq!(sim.check_invariants(), Ok(1));
            assert_eq!(sim.stuck_total, 3);
            assert_eq!(sim.acc, vec![0.0; 3], "credit consomme par chaque tete");
            let au_rouge = u64::from(credit_e1 < 1.0);
            assert_eq!(sim.rotations_au_rouge, au_rouge);
            assert_eq!(u64::from(sim.stats[h][0].rotations_au_rouge), au_rouge);
            assert_eq!(
                sim.vehicles[1].earliest_exit_s,
                10.0 + sim.consts.free_tt[2]
            );
        }
    }

    /// Interblocage a deux aretes : e0 : 0 -> 1 et e1 : 1 -> 0, stockage 1, chacune en surnombre
    /// (2 vehicules) ; la tete de chaque arete attend une arete a S + 1, la regle simple du coince
    /// ne peut pas s'appliquer, seule la rotation debloque. Renvoie (instant de la premiere
    /// rotation, arrives, coinces, rotations au rouge, rotations de cycle) apres 3 x stuck_time.
    fn deux_aretes(p: &Params) -> (f64, u64, u64, u64, u64) {
        let n = net(2, &[(0, 1, 7.5), (1, 0, 7.5)]);
        let sig = SignalTable::none(2);
        let tr = trips(4);
        let routes = Routes {
            paths: vec![vec![0, 1], vec![1, 0]],
            trip_route: vec![Some(0); 4],
        };
        let sc = Scenario {
            net: &n,
            params: p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let mut sim = Sim::new(sc, CFG, 1).unwrap();
        place(&mut sim, &[(0, 0), (1, 0), (0, 0), (1, 0)]);
        let mut first = None;
        // Deux rotations successives amenent les vehicules dont c'est la derniere arete en tete.
        while sim.time() < 3.0 * p.engine.stuck_time_s {
            sim.step();
            assert!(sim.check_invariants().is_ok());
            if first.is_none() && sim.stuck_total > 0 {
                first = Some(sim.time());
            }
        }
        let first = first.expect("interblocage non resolu");
        (
            first,
            sim.arrived,
            sim.stuck_total,
            sim.rotations_au_rouge,
            sim.rotations_cycle,
        )
    }

    #[test]
    fn interblocage_a_deux_aretes_resolu_par_rotation_a_cycle_stuck_time() {
        // N1 : l'anneau plein (toutes les tetes bloquees) tourne apres cycle_stuck_time (30 s),
        // bien avant stuck_time (300 s).
        let p = params();
        let ct = p.engine.cycle_stuck_time_s();
        assert_eq!(ct, 30.0, "defaut DECISION PM N1");
        let (first, arrived, stuck, rouge, cyc) = deux_aretes(&p);
        let dt = p.engine.dt_s;
        assert!(
            first >= ct && first <= ct + 4.0 * dt,
            "premiere rotation a {first} s (attendu ~{ct} s)"
        );
        assert!(first < p.engine.stuck_time_s);
        assert_eq!(arrived, 4);
        assert_eq!(stuck, 4, "deux rotations de deux vehicules");
        assert_eq!(rouge, 0);
        assert_eq!(cyc, 2, "deux rotations par la regle du cycle");
    }

    #[test]
    fn interblocage_a_deux_aretes_sans_regle_n1_attend_stuck_time() {
        // cycle_stuck_time_s = stuck_time_s : comportement d'avant N1 (rotation apres 300 s),
        // comptee comme rotation de la regle du coince, pas du cycle.
        let mut p = params();
        p.engine.cycle_stuck_time_s = Some(p.engine.stuck_time_s);
        let (first, arrived, stuck, rouge, cyc) = deux_aretes(&p);
        assert!(
            first >= p.engine.stuck_time_s,
            "rotation avant stuck_time ({first} s)"
        );
        assert_eq!((arrived, stuck, rouge, cyc), (4, 4, 0, 0));
    }

    /// Anneau 0 -> 1 -> 2 -> 0, stockage 1, une tete par arete, chacune voulant l'arete suivante.
    fn anneau_trois() -> (Network, SignalTable, Vec<Trip>, Routes) {
        (
            net(3, &[(0, 1, 7.5), (1, 2, 7.5), (2, 0, 7.5)]),
            SignalTable::none(3),
            trips(3),
            Routes {
                paths: vec![vec![0, 1], vec![1, 2], vec![2, 0]],
                trip_route: vec![Some(0); 3],
            },
        )
    }

    #[test]
    fn n1_anneau_plein_de_trois_aretes_tourne_a_cycle_stuck_time() {
        // Anneau exactement plein (aucun surnombre) ; chaque vehicule fait deux aretes. Avant N1,
        // passage force S+1 a 300 s ; avec N1, rotation de l'anneau ~30 s apres le debut du
        // blocage, sans jamais depasser le stockage, puis chaque vehicule arrive.
        let p = params();
        let (n, sig, tr, routes) = anneau_trois();
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let mut sim = Sim::new(sc, CFG, 1).unwrap();
        place(&mut sim, &[(0, 0), (1, 0), (2, 0)]);
        let mut first = None;
        let mut block = None;
        while sim.time() < 400.0 && sim.arrived < 3 {
            let t = sim.time();
            sim.step();
            assert_eq!(sim.check_invariants(), Ok(0), "stockage depasse a {t} s");
            if block.is_none() {
                block = sim.blocked_since.iter().flatten().copied().reduce(f64::min);
            }
            if first.is_none() && sim.stuck_total > 0 {
                first = Some(t);
            }
        }
        let (b, f) = (block.unwrap(), first.expect("anneau non tourne"));
        let ct = p.engine.cycle_stuck_time_s();
        let dt = p.engine.dt_s;
        assert!(
            f - b >= ct - 1e-9 && f - b <= ct + 2.0 * dt,
            "rotation apres {} s de blocage (attendu ~{ct} s)",
            f - b
        );
        assert!(f - b < p.engine.stuck_time_s);
        assert_eq!(sim.rotations_cycle, 1);
        let per_edge: u32 = sim.stats.iter().flatten().map(|s| s.rotations_cycle).sum();
        assert_eq!(per_edge, 1);
        assert_eq!(sim.stuck_total, 3, "une rotation de trois vehicules");
        assert_eq!(sim.arrived, 3);
        assert_eq!(sim.rotations_au_rouge, 0);
    }

    #[test]
    fn n1_vehicule_isole_attend_stuck_time() {
        // e0 : 0 -> 1, e1 : 1 -> 2 (stockage 1). La tete de e1 n'est pas prete (sortie a 10^6 s) :
        // e1 est pleine mais il n'y a pas d'anneau. Le vehicule de e0 attend stuck_time (300 s),
        // jamais cycle_stuck_time, puis passe en surnombre ; aucune rotation de cycle.
        let p = params();
        let n = net(3, &[(0, 1, 7.5), (1, 2, 7.5)]);
        let sig = SignalTable::none(2);
        let tr = trips(2);
        let routes = Routes {
            paths: vec![vec![0, 1], vec![1]],
            trip_route: vec![Some(0); 2],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let mut sim = Sim::new(sc, CFG, 1).unwrap();
        place(&mut sim, &[(0, 0), (1, 0)]);
        sim.vehicles[1].earliest_exit_s = 1.0e6;
        let mut first = None;
        let mut block = None;
        while sim.time() < 400.0 {
            let t = sim.time();
            sim.step();
            if block.is_none() {
                block = sim.blocked_since[0];
            }
            if first.is_none() && sim.stuck_total > 0 {
                first = Some(t);
            }
        }
        let (b, f) = (block.unwrap(), first.expect("vehicule jamais debloque"));
        let dt = p.engine.dt_s;
        assert!(
            f - b >= p.engine.stuck_time_s - 1e-9 && f - b <= p.engine.stuck_time_s + 2.0 * dt,
            "passage force apres {} s de blocage (attendu stuck_time)",
            f - b
        );
        assert_eq!(sim.rotations_cycle, 0);
        assert_eq!(sim.stuck_total, 1);
        assert_eq!(
            sim.check_invariants(),
            Ok(1),
            "passage force en surnombre S+1"
        );
    }

    #[test]
    fn n1_rotation_refusee_si_une_tete_bloquee_depuis_moins_de_cycle_stuck_time() {
        // Anneau plein de trois aretes, tetes de e0 et e1 bloquees depuis 0 s, de e2 depuis 15 s.
        let p = params();
        let (n, sig, tr, routes) = anneau_trois();
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let init = |t: f64| {
            let mut sim = Sim::new(sc, CFG, 1).unwrap();
            place(&mut sim, &[(0, 0), (1, 0), (2, 0)]);
            sim.acc = vec![1.0; 3];
            sim.blocked_since = vec![Some(0.0), Some(0.0), Some(15.0)];
            let h = sim.hour_index(t);
            (sim, h)
        };
        // t = 35 s : e2 bloquee depuis 20 s < 30 s, pas de rotation de cycle.
        let (mut sim, h) = init(35.0);
        let before = queues(&sim);
        assert!(!sim.try_rotate(0, 35.0, h, true));
        assert_eq!(queues(&sim), before);
        assert_eq!((sim.rotations_cycle, sim.stuck_total), (0, 0));
        // Meme etat, appel de la regle du coince (stuck_time atteint par e0) : rotation sans
        // condition de duree sur les autres tetes, non comptee comme cycle.
        sim.rot_epoch += 1;
        assert!(sim.try_rotate(0, 35.0, h, false));
        assert_eq!(queues(&sim), vec![vec![2], vec![0], vec![1]]);
        assert_eq!(sim.rotations_cycle, 0);
        // t = 45 s : toutes les tetes bloquees depuis >= 30 s, rotation de cycle.
        let (mut sim, h) = init(45.0);
        assert!(sim.try_rotate(0, 45.0, h, true));
        assert_eq!(queues(&sim), vec![vec![2], vec![0], vec![1]]);
        assert_eq!(sim.rotations_cycle, 1);
        assert_eq!(sim.stats[h][0].rotations_cycle, 1);
        assert_eq!(sim.stuck_total, 3);
        assert_eq!(sim.blocked_since, vec![None; 3]);
    }

    #[test]
    fn rotation_refusee_si_une_arete_du_cycle_n_est_pas_pleine() {
        // Meme anneau, e2 de stockage 2 avec un seul vehicule : pas d'interblocage.
        let p = params();
        let n = net(3, &[(0, 1, 7.5), (1, 2, 7.5), (2, 0, 15.0)]);
        let sig = SignalTable::none(3);
        let tr = trips(4);
        let routes = Routes {
            paths: vec![vec![0, 1, 2], vec![1, 2, 0], vec![2, 0, 1]],
            trip_route: vec![Some(0); 4],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let mut sim = Sim::new(sc, CFG, 1).unwrap();
        assert_eq!(sim.consts.storage, vec![1, 1, 2]);
        place(&mut sim, &[(0, 0), (1, 0), (2, 0), (1, 0)]);
        sim.acc = vec![1.0; 3];
        let h = sim.hour_index(10.0);
        let before = queues(&sim);
        assert!(!sim.try_rotate(0, 10.0, h, false));
        assert_eq!(queues(&sim), before);
        assert_eq!(sim.stuck_total, 0);
    }

    #[test]
    fn rotation_refusee_si_la_chaine_ne_revient_pas_a_e() {
        // e0 : 0 -> 1 ; e1 : 1 -> 2 ; e2 : 2 -> 1. La chaine e0 -> e1 -> e2 -> e1 boucle
        // sans revenir a e0 : aucune rotation (sinon teleportation vers e0).
        let p = params();
        let n = net(3, &[(0, 1, 7.5), (1, 2, 7.5), (2, 1, 7.5)]);
        let sig = SignalTable::none(3);
        let tr = trips(4);
        let routes = Routes {
            paths: vec![vec![0, 1, 2], vec![1, 2, 1], vec![2, 1, 2]],
            trip_route: vec![Some(0); 4],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let mut sim = Sim::new(sc, CFG, 1).unwrap();
        // v0 sur e0, v1 puis v3 sur e1, v2 sur e2.
        place(&mut sim, &[(0, 0), (1, 0), (2, 0), (1, 0)]);
        sim.acc = vec![1.0; 3];
        let h = sim.hour_index(10.0);
        let before = queues(&sim);
        assert!(!sim.try_rotate(0, 10.0, h, false));
        assert_eq!(queues(&sim), before);
        assert_eq!(sim.check_invariants(), Ok(1));
    }

    /// P4 : ligne e0 -> e1, 2 000 departs sur e0 a destination e1 (fin d'itineraire).
    fn ligne_p4(caps: Option<ExitCaps>) -> SimOutput {
        let p = params();
        let n = net(3, &[(0, 1, 200.0), (1, 2, 200.0)]);
        let sig = SignalTable::none(2);
        let tr: Vec<Trip> = (0..2000)
            .map(|i| Trip {
                origin: 0,
                dest: 1,
                depart_s: f64::from(i) * 1.8,
            })
            .collect();
        let routes = Routes {
            paths: vec![vec![0, 1]],
            trip_route: vec![Some(0); tr.len()],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let sim = Sim::new(sc, CFG, 7).unwrap();
        match caps {
            Some(c) => sim.with_exit_caps(c).unwrap().run(),
            None => sim.run(),
        }
    }

    #[test]
    fn p4_plafond_de_frontiere_borne_les_sorties_de_fin_d_itineraire() {
        let libre = ligne_p4(None);
        let capee = ligne_p4(Some(ExitCaps {
            first_hour: 0,
            rate_vph: vec![None, Some(vec![600.0])],
        }));
        let sorties = |o: &SimOutput| o.stats[0][1].exits;
        assert!(sorties(&libre) > 1500, "reference : {}", sorties(&libre));
        // 600 veh/h sur 3 600 s : au plus 600 + 1 (credit initial d'un vehicule).
        assert!(sorties(&capee) <= 601 && sorties(&capee) >= 590);
        assert!(capee.exit_cap_waits > 0);
        assert_eq!(libre.exit_cap_waits, 0);
        assert_eq!(capee.departed, capee.arrived + capee.en_cours);
    }

    #[test]
    fn p4_plafonds_absents_ou_vides_dynamique_inchangee() {
        let libre = ligne_p4(None);
        let vide = ligne_p4(Some(ExitCaps {
            first_hour: 0,
            rate_vph: vec![None, None],
        }));
        assert_eq!(libre.stats, vide.stats);
        assert_eq!(libre.trip_arrival_s.len(), vide.trip_arrival_s.len());
        for (a, b) in libre.trip_arrival_s.iter().zip(&vide.trip_arrival_s) {
            assert_eq!(a.to_bits(), b.to_bits());
        }
        assert!(ligne_p4(None)
            .stats
            .iter()
            .zip(&libre.stats)
            .all(|(a, b)| a == b));
        // Taille fausse ou debit negatif : refuses.
        let p = params();
        let n = net(3, &[(0, 1, 200.0), (1, 2, 200.0)]);
        let sig = SignalTable::none(2);
        let tr = trips(1);
        let routes = Routes {
            paths: vec![vec![0, 1]],
            trip_route: vec![Some(0)],
        };
        let sc = Scenario {
            net: &n,
            params: &p,
            signals: &sig,
            trips: &tr,
            routes: &routes,
        };
        let bad = |c: ExitCaps| Sim::new(sc, CFG, 1).unwrap().with_exit_caps(c).is_err();
        assert!(bad(ExitCaps {
            first_hour: 0,
            rate_vph: vec![None],
        }));
        assert!(bad(ExitCaps {
            first_hour: 0,
            rate_vph: vec![None, Some(vec![-1.0])],
        }));
    }
}
