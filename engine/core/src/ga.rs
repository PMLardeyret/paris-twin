//! Algorithme genetique de niveau 1 (ADR-001, PROGRAMME phase 4 ; squelette ADR-011 etape 3).
//!
//! Individu = un jeu de genes par carrefour optimise : cycle `C`, poids de partage du vert
//! `w_k` (un par phase) et decalage en fraction du cycle `phi`. Decodage (contraintes DURES, un
//! individu decode est toujours faisable, jamais penalise) :
//!
//! - intervert (jaune + rouge integral) et temps perdu : ceux des parametres, jamais des genes ;
//! - vert affiche minimal de la phase k : `m_k = max(min_green_s, plancher pieton_k)`
//!   (`signals::pedestrian_floor_s`, calcule par l'appelant ; `None` = pas de plancher) ;
//! - cycle dans `[max(cycle_min_s, sum m_k + n x intervert), cycle_max_s]` ; un carrefour dont la
//!   borne basse depasse `cycle_max_s` est infaisable : erreur, jamais de correction silencieuse ;
//! - `G_k = m_k + (C - n x intervert - sum m) x w_k / sum w` ; decalage `phi x C`.
//!
//! Operateurs : selection par tournoi, croisement uniforme par carrefour (le bloc de genes d'un
//! carrefour vient d'un seul parent), mutation gaussienne bornee (reflexion aux bornes ; decalage
//! circulaire), elitisme. Tous les tirages viennent d'un seul `ChaCha8Rng` seme par la graine de
//! l'AG, dans le fil principal ; les evaluations sont paralleles (rayon) mais ordonnees : le
//! journal ne depend pas du nombre de fils.

use crate::demand::Trip;
use crate::error::{invalid, Result};
use crate::network::{EdgeConsts, Network};
use crate::output::{loop_occupancy, write_parquet};
use crate::params::Signals;
use crate::routing::Routes;
use crate::signals::{pedestrian_violations, Plan, PlanSource};
use crate::sim::SimOutput;
use arrow::array::{ArrayRef, Float64Array, Int64Array, StringArray, UInt32Array, UInt64Array};
use arrow::datatypes::{DataType, Field, Schema};
use arrow::record_batch::RecordBatch;
use rand::{RngExt, SeedableRng};
use rand_chacha::ChaCha8Rng;
use rayon::prelude::*;
use serde::Serialize;
use std::path::Path;
use std::sync::Arc;

/// Borne basse des poids de partage (evite un poids nul, donc une somme nulle).
pub const W_MIN: f64 = 1e-3;
/// Tolerance numerique des controles de contraintes (s).
const TOL_S: f64 = 1e-6;

/// Un carrefour optimise : structure de phases figee (celle du plan de reference).
#[derive(Debug, Clone)]
pub struct NodeSpec {
    /// Indice dense du noeud dans le reseau simule.
    pub node: usize,
    /// Identifiant externe (`node_id`), pour les sorties.
    pub node_id: i64,
    /// Aretes entrantes servies par phase (indices denses du reseau simule).
    pub phase_edges: Vec<Vec<usize>>,
    /// Identifiants externes des memes aretes (sorties au format `signals::read_plans`).
    pub phase_edge_ids: Vec<Vec<i64>>,
    /// Plancher pieton du vert affiche par phase (s) ; None = largeur inconnue, pas de plancher.
    pub ped_floor_s: Vec<Option<f64>>,
}

impl NodeSpec {
    /// Vert affiche minimal par phase : max(vert minimal, plancher pieton).
    pub fn min_greens(&self, sig: &Signals) -> Vec<f64> {
        self.ped_floor_s
            .iter()
            .map(|f| f.map_or(sig.min_green_s, |f| f.max(sig.min_green_s)))
            .collect()
    }
}

/// Genes d'un carrefour.
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct NodeGenes {
    pub cycle_s: f64,
    /// Poids de partage du vert disponible au-dela des minima, dans [W_MIN, 1].
    pub weights: Vec<f64>,
    /// Decalage en fraction du cycle, dans [0, 1).
    pub offset_frac: f64,
}

/// Individu : genes de chaque carrefour, dans l'ordre de `Problem::specs`.
pub type Genome = Vec<NodeGenes>;

/// Probleme : carrefours optimises, bornes et parametres des feux.
#[derive(Debug, Clone)]
pub struct Problem {
    pub specs: Vec<NodeSpec>,
    pub sig: Signals,
    /// Bornes du cycle par carrefour (borne basse relevee par les minima de vert).
    pub cycle_bounds: Vec<(f64, f64)>,
    /// Etiquette des plans decodes.
    pub source: PlanSource,
}

/// Reflexion de `x` dans [lo, hi].
fn reflect(x: f64, lo: f64, hi: f64) -> f64 {
    let w = hi - lo;
    if w <= 0.0 {
        return lo;
    }
    let mut y = (x - lo).rem_euclid(2.0 * w);
    if y > w {
        y = 2.0 * w - y;
    }
    lo + y
}

/// Tirage gaussien centre reduit (Box-Muller).
fn gauss(rng: &mut ChaCha8Rng) -> f64 {
    let u1: f64 = 1.0 - rng.random::<f64>();
    let u2: f64 = rng.random::<f64>();
    (-2.0 * u1.ln()).sqrt() * (2.0 * std::f64::consts::PI * u2).cos()
}

impl Problem {
    /// Valide les carrefours et calcule les bornes de cycle ; erreur si un carrefour est
    /// infaisable (minima de vert + interverts > cycle maximal).
    pub fn new(specs: Vec<NodeSpec>, sig: &Signals, source: PlanSource) -> Result<Self> {
        if specs.is_empty() {
            return invalid("AG : aucun carrefour a optimiser");
        }
        let inter = sig.yellow_s + sig.all_red_s;
        let mut bounds = Vec::with_capacity(specs.len());
        for s in &specs {
            let n = s.phase_edges.len();
            if n == 0 || s.ped_floor_s.len() != n || s.phase_edge_ids.len() != n {
                return invalid(format!(
                    "AG : noeud {} : phases, planchers et identifiants de tailles differentes",
                    s.node_id
                ));
            }
            let lo_min: f64 = s.min_greens(sig).iter().sum::<f64>() + n as f64 * inter;
            let lo = sig.cycle_min_s.max(lo_min);
            if lo > sig.cycle_max_s + TOL_S {
                return invalid(format!(
                    "AG : noeud {} infaisable : minima de vert et interverts {lo_min:.2} s > cycle \
                     maximal {} s",
                    s.node_id, sig.cycle_max_s
                ));
            }
            bounds.push((lo.min(sig.cycle_max_s), sig.cycle_max_s));
        }
        Ok(Self {
            specs,
            sig: sig.clone(),
            cycle_bounds: bounds,
            source,
        })
    }

    /// Nombre de genes d'un individu.
    pub fn n_genes(&self) -> usize {
        self.specs.iter().map(|s| s.phase_edges.len() + 2).sum()
    }

    /// Genes dans leurs bornes (sinon erreur : un genome hors bornes est un defaut du code).
    fn check_genes(&self, g: &Genome) -> Result<()> {
        if g.len() != self.specs.len() {
            return invalid("AG : genome de mauvaise taille");
        }
        for ((s, x), &(lo, hi)) in self.specs.iter().zip(g).zip(&self.cycle_bounds) {
            let ok = x.cycle_s >= lo - TOL_S
                && x.cycle_s <= hi + TOL_S
                && x.weights.len() == s.phase_edges.len()
                && x.weights.iter().all(|w| (W_MIN..=1.0).contains(w))
                && (0.0..1.0).contains(&x.offset_frac);
            if !ok {
                return invalid(format!(
                    "AG : noeud {} : genes hors bornes {x:?}",
                    s.node_id
                ));
            }
        }
        Ok(())
    }

    /// Verts affiches d'un carrefour.
    fn greens(&self, i: usize, x: &NodeGenes) -> Vec<f64> {
        let s = &self.specs[i];
        let n = s.phase_edges.len() as f64;
        let m = s.min_greens(&self.sig);
        let avail =
            (x.cycle_s - n * (self.sig.yellow_s + self.sig.all_red_s) - m.iter().sum::<f64>())
                .max(0.0);
        let ws: f64 = x.weights.iter().sum();
        m.iter()
            .zip(&x.weights)
            .map(|(mk, w)| mk + avail * w / ws)
            .collect()
    }

    /// Plans de feux d'un individu (un par carrefour, ordre de `specs`).
    pub fn decode(&self, g: &Genome) -> Result<Vec<Plan>> {
        self.check_genes(g)?;
        self.specs
            .iter()
            .zip(g)
            .enumerate()
            .map(|(i, (s, x))| {
                let greens = self.greens(i, x);
                let c: f64 = greens.iter().sum::<f64>()
                    + s.phase_edges.len() as f64 * (self.sig.yellow_s + self.sig.all_red_s);
                let mut off = x.offset_frac * c;
                if off >= c {
                    off = 0.0;
                }
                Plan::from_greens(
                    s.node,
                    s.phase_edges.clone(),
                    &greens,
                    off,
                    &self.sig,
                    self.source,
                )
            })
            .collect()
    }

    /// Contraintes dures d'un jeu de plans : cycle dans les bornes reglementaires, cycle = somme
    /// des verts + interverts, vert minimal, plancher pieton, decalage dans [0, C), structure de
    /// phases inchangee. Appelee sur CHAQUE individu evalue.
    pub fn check(&self, plans: &[Plan]) -> Result<()> {
        if plans.len() != self.specs.len() {
            return invalid("AG : nombre de plans different du nombre de carrefours");
        }
        let inter = self.sig.yellow_s + self.sig.all_red_s;
        for (s, p) in self.specs.iter().zip(plans) {
            let id = s.node_id;
            if p.node != s.node || p.phases.len() != s.phase_edges.len() {
                return invalid(format!("AG : noeud {id} : structure de phases modifiee"));
            }
            for (ph, es) in p.phases.iter().zip(&s.phase_edges) {
                if &ph.edges != es {
                    return invalid(format!("AG : noeud {id} : aretes des phases modifiees"));
                }
            }
            let c = p.cycle_s;
            if c < self.sig.cycle_min_s - TOL_S || c > self.sig.cycle_max_s + TOL_S {
                return invalid(format!("AG : noeud {id} : cycle {c} s hors des bornes"));
            }
            let greens: Vec<f64> = p.phases.iter().map(|ph| ph.green_s).collect();
            let sum = greens.iter().sum::<f64>() + greens.len() as f64 * inter;
            if (sum - c).abs() > TOL_S {
                return invalid(format!(
                    "AG : noeud {id} : cycle {c} != verts + interverts {sum}"
                ));
            }
            if greens.iter().any(|g| *g < self.sig.min_green_s - TOL_S) {
                return invalid(format!("AG : noeud {id} : vert sous le vert minimal"));
            }
            let v = pedestrian_violations(&greens, &s.ped_floor_s)?;
            if !v.is_empty() {
                return invalid(format!(
                    "AG : noeud {id} : plancher pieton viole, phases {v:?}"
                ));
            }
            if !(0.0..c).contains(&p.offset_s) {
                return invalid(format!("AG : noeud {id} : decalage hors de [0, C)"));
            }
        }
        Ok(())
    }

    /// Individu tire uniformement dans les bornes.
    pub fn random_genome(&self, rng: &mut ChaCha8Rng) -> Genome {
        self.specs
            .iter()
            .zip(&self.cycle_bounds)
            .map(|(s, &(lo, hi))| NodeGenes {
                cycle_s: lo + (hi - lo) * rng.random::<f64>(),
                weights: (0..s.phase_edges.len())
                    .map(|_| W_MIN + (1.0 - W_MIN) * rng.random::<f64>())
                    .collect(),
                offset_frac: rng.random::<f64>(),
            })
            .collect()
    }

    /// Individu le plus proche d'un jeu de plans existant (plan de reference) : cycle ramene dans
    /// les bornes, verts au-dela des minima en poids, decalage en fraction. Renvoie aussi les
    /// identifiants des carrefours dont le plan a du etre modifie (projection : plan non
    /// conforme aux minima ou aux bornes).
    pub fn encode(&self, plans: &[Plan]) -> Result<(Genome, Vec<i64>)> {
        if plans.len() != self.specs.len() {
            return invalid("AG : encodage, nombre de plans different");
        }
        let mut g = Vec::with_capacity(plans.len());
        let mut projected = Vec::new();
        for (i, (s, p)) in self.specs.iter().zip(plans).enumerate() {
            let (lo, hi) = self.cycle_bounds[i];
            let m = s.min_greens(&self.sig);
            let extra: Vec<f64> = p
                .phases
                .iter()
                .zip(&m)
                .map(|(ph, mk)| (ph.green_s - mk).max(0.0))
                .collect();
            let mx = extra.iter().copied().fold(0.0, f64::max);
            let weights = if mx > 0.0 {
                extra.iter().map(|e| (e / mx).max(W_MIN)).collect()
            } else {
                vec![1.0; extra.len()]
            };
            let x = NodeGenes {
                cycle_s: p.cycle_s.clamp(lo, hi),
                weights,
                offset_frac: (p.offset_s / p.cycle_s).rem_euclid(1.0),
            };
            let x = NodeGenes {
                offset_frac: if x.offset_frac < 1.0 {
                    x.offset_frac
                } else {
                    0.0
                },
                ..x
            };
            let back = self.greens(i, &x);
            let same = p.phases.len() == back.len()
                && p.phases
                    .iter()
                    .zip(&back)
                    .all(|(ph, b)| (ph.green_s - b).abs() <= TOL_S)
                && (p.cycle_s - x.cycle_s).abs() <= TOL_S;
            if !same {
                projected.push(s.node_id);
            }
            g.push(x);
        }
        Ok((g, projected))
    }

    /// Distance L2 normalisee entre deux individus (moyenne quadratique des composantes) :
    /// cycle / largeur de ses bornes, parts du vert disponible (w / somme w), decalage circulaire
    /// x 2 (dans [0, 1]). 0 = individus identiques.
    pub fn distance(&self, a: &Genome, b: &Genome) -> f64 {
        let mut sum = 0.0;
        let mut n = 0usize;
        for ((x, y), &(lo, hi)) in a.iter().zip(b).zip(&self.cycle_bounds) {
            let w = hi - lo;
            let dc = if w > 0.0 {
                (x.cycle_s - y.cycle_s) / w
            } else {
                0.0
            };
            sum += dc * dc;
            let sx: f64 = x.weights.iter().sum();
            let sy: f64 = y.weights.iter().sum();
            for (wx, wy) in x.weights.iter().zip(&y.weights) {
                let d = wx / sx - wy / sy;
                sum += d * d;
            }
            let d = (x.offset_frac - y.offset_frac).abs();
            let d = 2.0 * d.min(1.0 - d);
            sum += d * d;
            n += x.weights.len() + 2;
        }
        if n == 0 {
            0.0
        } else {
            (sum / n as f64).sqrt()
        }
    }

    /// Diversite d'une population : distance moyenne entre paires.
    pub fn diversity(&self, pop: &[Genome]) -> f64 {
        let mut s = 0.0;
        let mut k = 0usize;
        for i in 0..pop.len() {
            for j in (i + 1)..pop.len() {
                s += self.distance(&pop[i], &pop[j]);
                k += 1;
            }
        }
        if k == 0 {
            0.0
        } else {
            s / k as f64
        }
    }

    fn mutate(&self, g: &mut Genome, cfg: &GaConfig, p_m: f64, rng: &mut ChaCha8Rng) {
        for (x, &(lo, hi)) in g.iter_mut().zip(&self.cycle_bounds) {
            if rng.random::<f64>() < p_m {
                x.cycle_s = reflect(x.cycle_s + cfg.sigma_frac * (hi - lo) * gauss(rng), lo, hi);
            }
            for w in x.weights.iter_mut() {
                if rng.random::<f64>() < p_m {
                    *w = reflect(*w + cfg.sigma_frac * (1.0 - W_MIN) * gauss(rng), W_MIN, 1.0);
                }
            }
            if rng.random::<f64>() < p_m {
                let o = (x.offset_frac + cfg.sigma_frac * gauss(rng)).rem_euclid(1.0);
                x.offset_frac = if o < 1.0 { o } else { 0.0 };
            }
        }
    }
}

/// Reglages de l'AG. `brief` : valeurs du brief (population 50, 100 generations, elitisme
/// 10 %) ; les autres sont des choix de travail (DEC-log P4-nuit-3).
#[derive(Debug, Clone, Serialize)]
pub struct GaConfig {
    pub population: usize,
    pub generations: usize,
    pub elite: usize,
    pub tournament: usize,
    /// Probabilite qu'un bloc de carrefour vienne du second parent (croisement uniforme).
    pub p_node_crossover: f64,
    /// Probabilite de mutation par gene ; None = 1 / nombre de genes.
    pub p_mutation: Option<f64>,
    /// Ecart-type de la mutation, en fraction de la largeur des bornes du gene.
    pub sigma_frac: f64,
    pub seed: u64,
}

impl GaConfig {
    pub fn brief(seed: u64) -> Self {
        Self {
            population: 50,
            generations: 100,
            elite: 5,
            tournament: 3,
            p_node_crossover: 0.5,
            p_mutation: None,
            sigma_frac: 0.1,
            seed,
        }
    }

    pub fn validate(&self) -> Result<()> {
        let p_ok = |p: f64| (0.0..=1.0).contains(&p);
        if self.population < 2
            || self.elite >= self.population
            || self.tournament == 0
            || !p_ok(self.p_node_crossover)
            || !self.p_mutation.is_none_or(p_ok)
            || !(self.sigma_frac > 0.0 && self.sigma_frac.is_finite())
        {
            return invalid(format!("AG : reglages invalides {self:?}"));
        }
        Ok(())
    }
}

/// Journal d'une generation (0 = population initiale).
#[derive(Debug, Clone, PartialEq, Serialize)]
pub struct GenLog {
    pub generation: u32,
    pub best: f64,
    pub median: f64,
    pub worst: f64,
    pub mean: f64,
    pub diversity: f64,
    /// Evaluations cumulees depuis le debut.
    pub evaluations: u64,
}

/// Issue d'un run.
#[derive(Debug, Clone)]
pub struct GaOutcome {
    pub best: Genome,
    pub best_fitness: f64,
    pub log: Vec<GenLog>,
    /// Population finale triee par fitness croissante.
    pub population: Vec<(Genome, f64)>,
    /// Individus evalues, tous decodes et controles (`Problem::check`).
    pub evaluations: u64,
}

fn median(sorted: &[f64]) -> f64 {
    let n = sorted.len();
    if n == 0 {
        return f64::NAN;
    }
    if n % 2 == 1 {
        sorted[n / 2]
    } else {
        0.5 * (sorted[n / 2 - 1] + sorted[n / 2])
    }
}

fn gen_log(pb: &Problem, g: u32, pop: &[Genome], fit: &[f64], evals: u64) -> GenLog {
    let mut s = fit.to_vec();
    s.sort_by(f64::total_cmp);
    GenLog {
        generation: g,
        best: s[0],
        median: median(&s),
        worst: s[s.len() - 1],
        mean: s.iter().sum::<f64>() / s.len() as f64,
        diversity: pb.diversity(pop),
        evaluations: evals,
    }
}

/// Indices tries par fitness croissante (egalite : plus petit indice).
fn ranking(fit: &[f64]) -> Vec<usize> {
    let mut idx: Vec<usize> = (0..fit.len()).collect();
    idx.sort_by(|&a, &b| fit[a].total_cmp(&fit[b]).then(a.cmp(&b)));
    idx
}

fn tournament(fit: &[f64], k: usize, rng: &mut ChaCha8Rng) -> usize {
    let mut best = rng.random_range(0..fit.len());
    for _ in 1..k {
        let c = rng.random_range(0..fit.len());
        if fit[c].total_cmp(&fit[best]).then(c.cmp(&best)).is_lt() {
            best = c;
        }
    }
    best
}

/// Lance l'AG. `init` : individus imposes dans la population initiale (plan de reference),
/// le reste tire au hasard. `fitness` : a minimiser, finie ; recoit les plans decodes et deja
/// controles. `on_gen` : appele apres chaque generation (journal, progression).
pub fn run<F>(
    pb: &Problem,
    cfg: &GaConfig,
    init: &[Genome],
    fitness: F,
    mut on_gen: impl FnMut(&GenLog),
) -> Result<GaOutcome>
where
    F: Fn(&[Plan]) -> Result<f64> + Sync,
{
    cfg.validate()?;
    if init.len() > cfg.population {
        return invalid("AG : plus d'individus imposes que la population");
    }
    let p_m = cfg.p_mutation.unwrap_or(1.0 / pb.n_genes().max(1) as f64);
    let mut rng = ChaCha8Rng::seed_from_u64(cfg.seed);
    let eval = |gs: &[Genome]| -> Result<Vec<f64>> {
        gs.par_iter()
            .map(|g| {
                let plans = pb.decode(g)?;
                pb.check(&plans)?;
                let f = fitness(&plans)?;
                if !f.is_finite() {
                    return invalid(format!("AG : fitness non finie {f}"));
                }
                Ok(f)
            })
            .collect()
    };
    let mut pop: Vec<Genome> = init.to_vec();
    while pop.len() < cfg.population {
        pop.push(pb.random_genome(&mut rng));
    }
    let mut fit = eval(&pop)?;
    let mut evals = pop.len() as u64;
    let mut log = vec![gen_log(pb, 0, &pop, &fit, evals)];
    on_gen(&log[0]);
    for g in 1..=cfg.generations {
        let order = ranking(&fit);
        let mut next: Vec<Genome> = order[..cfg.elite].iter().map(|&i| pop[i].clone()).collect();
        let mut next_fit: Vec<f64> = order[..cfg.elite].iter().map(|&i| fit[i]).collect();
        let mut children = Vec::with_capacity(cfg.population - cfg.elite);
        while next.len() + children.len() < cfg.population {
            let a = tournament(&fit, cfg.tournament, &mut rng);
            let b = tournament(&fit, cfg.tournament, &mut rng);
            let mut child: Genome = pop[a]
                .iter()
                .zip(&pop[b])
                .map(|(x, y)| {
                    if rng.random::<f64>() < cfg.p_node_crossover {
                        y.clone()
                    } else {
                        x.clone()
                    }
                })
                .collect();
            pb.mutate(&mut child, cfg, p_m, &mut rng);
            children.push(child);
        }
        let cf = eval(&children)?;
        evals += children.len() as u64;
        next.extend(children);
        next_fit.extend(cf);
        pop = next;
        fit = next_fit;
        let l = gen_log(pb, g as u32, &pop, &fit, evals);
        on_gen(&l);
        log.push(l);
    }
    let order = ranking(&fit);
    let population: Vec<(Genome, f64)> = order.iter().map(|&i| (pop[i].clone(), fit[i])).collect();
    Ok(GaOutcome {
        best: population[0].0.clone(),
        best_fitness: population[0].1,
        log,
        population,
        evaluations: evals,
    })
}

/// Journal par generation (Parquet `run_<graine>.parquet`) : generation, best, median, worst,
/// mean, diversity, evaluations, ga_seed. Aucun temps de mur (sortie deterministe).
pub fn journal_batch(log: &[GenLog], seed: u64) -> Result<RecordBatch> {
    let f = |name: &str| Field::new(name, DataType::Float64, false);
    let schema = Arc::new(Schema::new(vec![
        Field::new("generation", DataType::UInt32, false),
        f("best"),
        f("median"),
        f("worst"),
        f("mean"),
        f("diversity"),
        Field::new("evaluations", DataType::UInt64, false),
        Field::new("ga_seed", DataType::UInt64, false),
    ]));
    let col = |g: &dyn Fn(&GenLog) -> f64| -> ArrayRef {
        Arc::new(Float64Array::from(log.iter().map(g).collect::<Vec<_>>()))
    };
    let cols: Vec<ArrayRef> = vec![
        Arc::new(UInt32Array::from(
            log.iter().map(|l| l.generation).collect::<Vec<_>>(),
        )),
        col(&|l| l.best),
        col(&|l| l.median),
        col(&|l| l.worst),
        col(&|l| l.mean),
        col(&|l| l.diversity),
        Arc::new(UInt64Array::from(
            log.iter().map(|l| l.evaluations).collect::<Vec<_>>(),
        )),
        Arc::new(UInt64Array::from(vec![seed; log.len()])),
    ];
    Ok(RecordBatch::try_new(schema, cols)?)
}

/// Plans au format de `signals::read_plans` (une ligne par noeud, phase, arete ; phase sans
/// arete : `edge_id` nul), avec l'etiquette `label`.
pub fn plans_batch(pb: &Problem, plans: &[Plan], label: &str) -> Result<RecordBatch> {
    let (mut node, mut phase, mut edge) = (Vec::new(), Vec::new(), Vec::new());
    let (mut green, mut off, mut cyc, mut src) = (Vec::new(), Vec::new(), Vec::new(), Vec::new());
    for (s, p) in pb.specs.iter().zip(plans) {
        for (k, ph) in p.phases.iter().enumerate() {
            let ids: Vec<Option<i64>> = if s.phase_edge_ids[k].is_empty() {
                vec![None]
            } else {
                s.phase_edge_ids[k].iter().map(|&e| Some(e)).collect()
            };
            for e in ids {
                node.push(s.node_id);
                phase.push(k as i64);
                edge.push(e);
                green.push(ph.green_s);
                off.push(p.offset_s);
                cyc.push(p.cycle_s);
                src.push(label.to_string());
            }
        }
    }
    let schema = Arc::new(Schema::new(vec![
        Field::new("node_id", DataType::Int64, false),
        Field::new("phase", DataType::Int64, false),
        Field::new("edge_id", DataType::Int64, true),
        Field::new("green_s", DataType::Float64, false),
        Field::new("offset_s", DataType::Float64, false),
        Field::new("cycle_s", DataType::Float64, false),
        Field::new("source", DataType::Utf8, false),
    ]));
    let cols: Vec<ArrayRef> = vec![
        Arc::new(Int64Array::from(node)),
        Arc::new(Int64Array::from(phase)),
        Arc::new(Int64Array::from(edge)),
        Arc::new(Float64Array::from(green)),
        Arc::new(Float64Array::from(off)),
        Arc::new(Float64Array::from(cyc)),
        Arc::new(StringArray::from(src)),
    ];
    Ok(RecordBatch::try_new(schema, cols)?)
}

/// Ecrit un lot Parquet dans `path`.
pub fn write_batch(path: &Path, b: &RecordBatch) -> Result<()> {
    let f = std::fs::File::create(path)?;
    write_parquet(std::io::BufWriter::new(f), b)
}

/// Temps perdu d'une simulation.
#[derive(Debug, Clone, Copy, Default, PartialEq, Serialize)]
pub struct LostTime {
    /// Somme sur les trajets mesures de (arrivee - depart - temps a vide de l'itineraire), en
    /// vehicule-secondes ; trajet non arrive : compte jusqu'a la fin de la simulation.
    pub lost_veh_s: f64,
    /// Trajets mesures (depart >= `from_s`, itineraire connu).
    pub trips: u64,
    pub unarrived: u64,
    pub unroutable: u64,
    /// (arete, heure) dont l'occupation de boucle depasse le seuil « bloque ».
    pub blocked_edge_hours: u64,
}

/// Temps perdu total des trajets partis a partir de `from_s` et nombre d'aretes-heures
/// « bloquees » (occupation de boucle > `blocked_occupancy`, `output::loop_occupancy`).
pub fn lost_time(
    net: &Network,
    consts: &EdgeConsts,
    trips: &[Trip],
    routes: &Routes,
    out: &SimOutput,
    from_s: f64,
    blocked_occupancy: f64,
) -> Result<LostTime> {
    if out.trip_arrival_s.len() != trips.len() || routes.trip_route.len() != trips.len() {
        return invalid("temps perdu : trajets, itineraires et arrivees de tailles differentes");
    }
    let ff: Vec<f64> = routes
        .paths
        .iter()
        .map(|p| p.iter().map(|&e| consts.free_tt[e as usize]).sum())
        .collect();
    let mut r = LostTime::default();
    for (i, t) in trips.iter().enumerate() {
        if t.depart_s < from_s {
            continue;
        }
        let Some(ri) = routes.trip_route[i] else {
            r.unroutable += 1;
            continue;
        };
        let free = ff[ri as usize];
        let a = out.trip_arrival_s[i];
        r.trips += 1;
        if a.is_finite() {
            r.lost_veh_s += a - t.depart_s - free;
        } else {
            r.unarrived += 1;
            r.lost_veh_s += (out.end_time_s - t.depart_s - free).max(0.0);
        }
    }
    for (h, row) in out.stats.iter().enumerate() {
        let secs = out.hour_seconds.get(h).copied().unwrap_or(0.0);
        if secs <= 0.0 {
            continue;
        }
        r.blocked_edge_hours += row
            .iter()
            .enumerate()
            .filter(|(e, s)| loop_occupancy(net, consts, *e, s, secs) > blocked_occupancy)
            .count() as u64;
    }
    Ok(r)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sig() -> Signals {
        Signals {
            cycle_min_s: 50.0,
            cycle_max_s: 90.0,
            cycle_max_tram_s: 120.0,
            yellow_s: 3.0,
            min_green_s: 7.0,
            all_red_s: 2.0,
            lost_time_per_phase_s: 5.0,
            design_flow_ratio: [("default".to_string(), 0.15)].into_iter().collect(),
        }
    }

    fn spec(node: usize, n: usize, floors: Vec<Option<f64>>) -> NodeSpec {
        NodeSpec {
            node,
            node_id: node as i64 + 100,
            phase_edges: (0..n).map(|k| vec![node * 10 + k]).collect(),
            phase_edge_ids: (0..n).map(|k| vec![(node * 10 + k) as i64]).collect(),
            ped_floor_s: floors,
        }
    }

    #[test]
    fn reflexion_dans_les_bornes() {
        assert_eq!(reflect(5.0, 0.0, 10.0), 5.0);
        assert!((reflect(12.0, 0.0, 10.0) - 8.0).abs() < 1e-12);
        assert!((reflect(-3.0, 0.0, 10.0) - 3.0).abs() < 1e-12);
        assert!((reflect(27.0, 0.0, 10.0) - 7.0).abs() < 1e-12);
        assert_eq!(reflect(3.0, 2.0, 2.0), 2.0);
    }

    #[test]
    fn plancher_pieton_releve_la_borne_basse_du_cycle() {
        let s = sig();
        // Plancher 40 s sur la phase 0 : 40 + 7 + 2 x 5 = 57 > 50.
        let pb = Problem::new(
            vec![spec(0, 2, vec![Some(40.0), None])],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        assert!((pb.cycle_bounds[0].0 - 57.0).abs() < 1e-12);
        // Infaisable : 60 + 30 + 10 > 90.
        let e = Problem::new(
            vec![spec(0, 2, vec![Some(60.0), Some(30.0)])],
            &s,
            PlanSource::GaCandidate,
        );
        assert!(e.is_err());
    }

    #[test]
    fn tout_individu_tire_et_mute_est_conforme() {
        let s = sig();
        let pb = Problem::new(
            vec![
                spec(0, 2, vec![Some(25.0), None]),
                spec(1, 3, vec![None, Some(12.0), Some(9.0)]),
                spec(2, 2, vec![None, None]),
            ],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let cfg = GaConfig {
            p_mutation: Some(1.0),
            sigma_frac: 0.5,
            ..GaConfig::brief(3)
        };
        let mut rng = ChaCha8Rng::seed_from_u64(9);
        for _ in 0..2000 {
            let mut g = pb.random_genome(&mut rng);
            pb.mutate(&mut g, &cfg, 1.0, &mut rng);
            let plans = pb.decode(&g).unwrap();
            pb.check(&plans).unwrap();
            for p in &plans {
                assert!(p.cycle_s >= 50.0 - 1e-9 && p.cycle_s <= 90.0 + 1e-9);
                // Jaune et rouge integral fixes : vert effectif = vert affiche + 5 - 5.
                for k in 0..p.phases.len() {
                    assert!((p.effective_green(k) - p.phases[k].green_s).abs() < 1e-9);
                }
            }
            assert!(plans[0].phases[0].green_s >= 25.0 - 1e-9);
            assert!(plans[1].phases[1].green_s >= 12.0 - 1e-9);
        }
    }

    #[test]
    fn controle_refuse_un_plan_sous_plancher() {
        let s = sig();
        let pb = Problem::new(
            vec![spec(0, 2, vec![Some(30.0), None])],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let bad = Plan::from_greens(
            0,
            vec![vec![0], vec![1]],
            &[20.0, 30.0],
            0.0,
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        assert!(pb.check(&[bad]).is_err());
        // Genes hors bornes : refus au decodage.
        let g = vec![NodeGenes {
            cycle_s: 95.0,
            weights: vec![0.5, 0.5],
            offset_frac: 0.0,
        }];
        assert!(pb.decode(&g).is_err());
    }

    #[test]
    fn encodage_du_plan_de_reference() {
        let s = sig();
        let pb = Problem::new(
            vec![
                spec(0, 2, vec![None, None]),
                spec(1, 2, vec![Some(40.0), None]),
            ],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let p0 = Plan::from_greens(
            0,
            vec![vec![0], vec![1]],
            &[40.0, 30.0],
            12.0,
            &s,
            PlanSource::ReferenceA,
        )
        .unwrap();
        let p1 = Plan::from_greens(
            1,
            vec![vec![10], vec![11]],
            &[20.0, 50.0],
            0.0,
            &s,
            PlanSource::ReferenceA,
        )
        .unwrap();
        let (g, proj) = pb.encode(&[p0.clone(), p1]).unwrap();
        // Noeud 0 conforme : retrouve exactement ; noeud 1 sous le plancher : projete.
        assert_eq!(proj, vec![101]);
        let back = pb.decode(&g).unwrap();
        pb.check(&back).unwrap();
        assert!((back[0].cycle_s - p0.cycle_s).abs() < 1e-9);
        assert!((back[0].phases[0].green_s - 40.0).abs() < 1e-9);
        assert!((back[0].offset_s - 12.0).abs() < 1e-9);
        assert!(back[1].phases[0].green_s >= 40.0 - 1e-9);
    }

    #[test]
    fn distance_nulle_et_bornee() {
        let s = sig();
        let pb = Problem::new(
            vec![spec(0, 2, vec![None, None])],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let mut rng = ChaCha8Rng::seed_from_u64(1);
        let a = pb.random_genome(&mut rng);
        assert_eq!(pb.distance(&a, &a), 0.0);
        for _ in 0..200 {
            let b = pb.random_genome(&mut rng);
            let d = pb.distance(&a, &b);
            assert!((0.0..=1.0).contains(&d));
            assert!((d - pb.distance(&b, &a)).abs() < 1e-15);
        }
        // Decalage circulaire : 0,05 et 0,95 sont proches.
        let x = |o| {
            vec![NodeGenes {
                cycle_s: 60.0,
                weights: vec![0.5, 0.5],
                offset_frac: o,
            }]
        };
        assert!((pb.distance(&x(0.05), &x(0.95)) - (0.2f64 * 0.2 / 4.0).sqrt()).abs() < 1e-12);
    }

    /// Fitness analytique : cycle cible 70 s (noeud 0) et 55 s (noeud 1), part de la phase 0
    /// cible 0,6 ; l'AG doit s'en approcher et le journal etre deterministe.
    fn analytic(plans: &[Plan]) -> Result<f64> {
        let tgt = [(70.0, 0.6), (55.0, 0.6)];
        Ok(plans
            .iter()
            .zip(tgt)
            .map(|(p, (c, s))| {
                let e0 = p.effective_green(0);
                let sh = e0 / (e0 + p.effective_green(1));
                ((p.cycle_s - c) / 40.0).powi(2) + (sh - s).powi(2)
            })
            .sum())
    }

    fn analytic_run(threads: usize) -> GaOutcome {
        let s = sig();
        let pb = Problem::new(
            vec![spec(0, 2, vec![None, None]), spec(1, 2, vec![None, None])],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let pool = rayon::ThreadPoolBuilder::new()
            .num_threads(threads)
            .build()
            .unwrap();
        pool.install(|| run(&pb, &GaConfig::brief(7), &[], analytic, |_| {}).unwrap())
    }

    #[test]
    fn ag_converge_sur_une_fitness_analytique_et_deterministe() {
        let a = analytic_run(1);
        let b = analytic_run(4);
        assert_eq!(a.log, b.log, "journal dependant du nombre de fils");
        assert_eq!(a.best, b.best);
        assert_eq!(a.log.len(), 101);
        assert_eq!(a.evaluations, 50 + 100 * 45);
        // Elitisme : le meilleur ne se degrade jamais.
        for w in a.log.windows(2) {
            assert!(w[1].best <= w[0].best);
        }
        assert!(a.best_fitness < 1e-3, "fitness finale {}", a.best_fitness);
        assert!((a.best[0].cycle_s - 70.0).abs() < 1.5, "{:?}", a.best[0]);
        assert!((a.best[1].cycle_s - 55.0).abs() < 1.5, "{:?}", a.best[1]);
        let journal = journal_batch(&a.log, 7).unwrap();
        assert_eq!(journal.num_rows(), 101);
    }

    #[test]
    fn graines_differentes_runs_differents() {
        let s = sig();
        let pb = Problem::new(
            vec![spec(0, 2, vec![None, None])],
            &s,
            PlanSource::GaCandidate,
        )
        .unwrap();
        let cfg = |seed| GaConfig {
            population: 10,
            generations: 3,
            elite: 1,
            ..GaConfig::brief(seed)
        };
        let f = |p: &[Plan]| Ok(p[0].cycle_s);
        let a = run(&pb, &cfg(1), &[], f, |_| {}).unwrap();
        let b = run(&pb, &cfg(2), &[], f, |_| {}).unwrap();
        assert_ne!(a.log, b.log);
        // Reglages invalides refuses.
        let bad = GaConfig {
            elite: 10,
            ..cfg(1)
        };
        assert!(run(&pb, &bad, &[], f, |_| {}).is_err());
    }
}
