//! Feux a temps fixe : plan = (cycle, phases, partage du vert, decalage) par carrefour.
//!
//! Phase k : vert affiche G_k, puis jaune, puis rouge integral. Le temps perdu par phase l est
//! place en debut de phase : vert effectif = [T_k + l, T_k + G_k + jaune + rouge integral),
//! soit g_k = G_k + jaune + rouge integral - l. Webster : L = n x l, C0 = (1,5 L + 5) / (1 - Y),
//! verts effectifs proportionnels aux y_k.

use crate::error::{invalid, Result};
use crate::network::Network;
use crate::params::{Params, Signals};

/// Origine d'un plan.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum PlanSource {
    /// Webster par classe de voie, hors releve terrain.
    Reconstructed,
    /// Releve terrain (secteur).
    Field,
    /// Plan impose par un test.
    Test,
}

impl PlanSource {
    pub fn label(self) -> &'static str {
        match self {
            PlanSource::Reconstructed => "reconstructed",
            PlanSource::Field => "field",
            PlanSource::Test => "test",
        }
    }
}

/// Une phase : aretes entrantes servies et fenetre de vert effectif (relative au debut du cycle).
#[derive(Debug, Clone)]
pub struct PhaseTiming {
    pub edges: Vec<usize>,
    pub green_s: f64,
    pub eff_start_s: f64,
    pub eff_end_s: f64,
}

/// Plan de feux d'un carrefour.
#[derive(Debug, Clone)]
pub struct Plan {
    pub node: usize,
    pub cycle_s: f64,
    pub offset_s: f64,
    pub phases: Vec<PhaseTiming>,
    pub source: PlanSource,
}

impl Plan {
    /// Construit un plan a partir des verts affiches.
    pub fn from_greens(
        node: usize,
        phase_edges: Vec<Vec<usize>>,
        greens_s: &[f64],
        offset_s: f64,
        sig: &Signals,
        source: PlanSource,
    ) -> Result<Self> {
        if phase_edges.len() != greens_s.len() || greens_s.is_empty() {
            return invalid("plan : phases et verts de tailles differentes");
        }
        let inter = sig.yellow_s + sig.all_red_s;
        let mut t = 0.0;
        let mut phases = Vec::with_capacity(greens_s.len());
        for (edges, &g) in phase_edges.into_iter().zip(greens_s) {
            let end = t + g + inter;
            let start = t + sig.lost_time_per_phase_s;
            if !(g >= 0.0 && start < end) {
                return invalid(format!("plan noeud {node} : vert effectif nul ou negatif"));
            }
            phases.push(PhaseTiming {
                edges,
                green_s: g,
                eff_start_s: start,
                eff_end_s: end,
            });
            t = end;
        }
        Ok(Self {
            node,
            cycle_s: t,
            offset_s,
            phases,
            source,
        })
    }

    /// Vert effectif de la phase `k` a l'instant `t`.
    pub fn is_green(&self, k: usize, t: f64) -> bool {
        let p = &self.phases[k];
        let tau = (t - self.offset_s).rem_euclid(self.cycle_s);
        tau >= p.eff_start_s && tau < p.eff_end_s
    }

    /// Part du pas [t, t + dt) passee en vert effectif pour la phase `k` (dt <= cycle).
    pub fn green_fraction(&self, k: usize, t: f64, dt: f64) -> f64 {
        let p = &self.phases[k];
        let c = self.cycle_s;
        let a = (t - self.offset_s).rem_euclid(c);
        let b = a + dt;
        let ov = |s: f64, e: f64| (b.min(e) - a.max(s)).max(0.0);
        ((ov(p.eff_start_s, p.eff_end_s) + ov(p.eff_start_s + c, p.eff_end_s + c)) / dt).min(1.0)
    }

    /// Duree du vert effectif de la phase `k`.
    pub fn effective_green(&self, k: usize) -> f64 {
        self.phases[k].eff_end_s - self.phases[k].eff_start_s
    }
}

/// Cycle optimal de Webster.
pub fn webster_cycle(lost_total_s: f64, y_total: f64) -> f64 {
    (1.5 * lost_total_s + 5.0) / (1.0 - y_total)
}

/// Verts affiches pour un cycle donne, verts effectifs proportionnels a y (Webster).
/// Phase a y = 0 (phase pietonne, aucune arete) : vert minimal. Vert minimal applique partout.
pub fn webster_greens(cycle_s: f64, y: &[f64], sig: &Signals) -> Result<Vec<f64>> {
    let n = y.len() as f64;
    let a = sig.yellow_s + sig.all_red_s - sig.lost_time_per_phase_s;
    let fixed: f64 = y
        .iter()
        .filter(|v| **v <= 0.0)
        .map(|_| sig.min_green_s)
        .sum();
    let n_var = y.iter().filter(|v| **v > 0.0).count() as f64;
    let y_var: f64 = y.iter().filter(|v| **v > 0.0).sum();
    let d_var = cycle_s - n * (sig.yellow_s + sig.all_red_s) - fixed;
    if n_var == 0.0 || d_var <= 0.0 {
        return invalid(format!("cycle {cycle_s} s trop court pour {n} phases"));
    }
    let g_eff_total = d_var + n_var * a;
    Ok(y.iter()
        .map(|&v| {
            if v <= 0.0 {
                sig.min_green_s
            } else {
                (g_eff_total * v / y_var - a).max(sig.min_green_s)
            }
        })
        .collect())
}

/// Plan Webster : cycle impose, ou C0 borne a [cycle_min, cycle_max] si `cycle_s` vaut None.
pub fn webster_plan(
    node: usize,
    phase_edges: Vec<Vec<usize>>,
    y: &[f64],
    cycle_s: Option<f64>,
    sig: &Signals,
    source: PlanSource,
) -> Result<Plan> {
    let c = match cycle_s {
        Some(c) => c,
        None => {
            let l = y.len() as f64 * sig.lost_time_per_phase_s;
            let yt: f64 = y.iter().sum();
            if yt >= 0.95 {
                sig.cycle_max_s
            } else {
                webster_cycle(l, yt).clamp(sig.cycle_min_s, sig.cycle_max_s)
            }
        }
    };
    let greens = webster_greens(c, y, sig)?;
    Plan::from_greens(node, phase_edges, &greens, 0.0, sig, source)
}

/// Deux groupes d'aretes entrantes par axe : reference = arete au plus grand nombre de voies,
/// groupe 0 = axes a <= 45 degres de la reference. Groupe 1 vide = phase pietonne.
pub fn split_two_phases(net: &Network, node: usize) -> Vec<Vec<usize>> {
    let ins = &net.in_edges[node];
    let mut g0 = Vec::new();
    let mut g1 = Vec::new();
    let Some(&reference) = ins.iter().max_by(|a, b| {
        net.edges[**a]
            .lanes
            .cmp(&net.edges[**b].lanes)
            .then(b.cmp(a))
    }) else {
        return vec![g0, g1];
    };
    let ra = net.axis_deg(reference);
    for &e in ins {
        let d = (net.axis_deg(e) - ra).abs();
        let d = d.min(180.0 - d);
        if d <= 45.0 {
            g0.push(e);
        } else {
            g1.push(e);
        }
    }
    vec![g0, g1]
}

/// Ensemble des plans et rattachement arete -> (plan, phase).
#[derive(Debug, Clone, Default)]
pub struct SignalTable {
    pub plans: Vec<Plan>,
    pub edge_signal: Vec<Option<(u32, u32)>>,
}

impl SignalTable {
    /// Aucun feu.
    pub fn none(n_edges: usize) -> Self {
        Self {
            plans: Vec::new(),
            edge_signal: vec![None; n_edges],
        }
    }

    /// A partir de plans explicites ; une arete ne peut appartenir qu'a une phase.
    pub fn from_plans(n_edges: usize, plans: Vec<Plan>) -> Result<Self> {
        let mut edge_signal = vec![None; n_edges];
        for (pi, p) in plans.iter().enumerate() {
            for (k, ph) in p.phases.iter().enumerate() {
                for &e in &ph.edges {
                    if e >= n_edges || edge_signal[e].is_some() {
                        return invalid(format!("arete {e} : rattachement de feu invalide"));
                    }
                    edge_signal[e] = Some((pi as u32, k as u32));
                }
            }
        }
        Ok(Self { plans, edge_signal })
    }

    /// Restriction a un sous-reseau (mode secteur seul) : chaque plan dont le noeud est garde
    /// conserve ses temps (cycle, verts, decalage) ; ses phases ne gardent que les aretes du
    /// sous-reseau. `edge_map` / `node_map` : indices parent -> sous-reseau.
    pub fn restrict(
        &self,
        edge_map: &[Option<usize>],
        node_map: &[Option<usize>],
        n_sub_edges: usize,
    ) -> Result<Self> {
        let mut plans = Vec::new();
        for p in &self.plans {
            let Some(node) = node_map.get(p.node).copied().flatten() else {
                continue;
            };
            let phases = p
                .phases
                .iter()
                .map(|ph| PhaseTiming {
                    edges: ph
                        .edges
                        .iter()
                        .filter_map(|&e| edge_map.get(e).copied().flatten())
                        .collect(),
                    ..ph.clone()
                })
                .collect();
            plans.push(Plan {
                node,
                phases,
                ..p.clone()
            });
        }
        Self::from_plans(n_sub_edges, plans)
    }

    /// Plans Webster par classe de voie sur tous les noeuds a feux, etiquetes `reconstructed`.
    /// y d'une phase = max des y de conception de ses aretes. Decalages nuls. Pas de tramway
    /// dans le reseau V1.2 : borne 120 s jamais utilisee.
    pub fn reconstruct(net: &Network, p: &Params) -> Result<Self> {
        let mut plans = Vec::new();
        for node in 0..net.node_ids.len() {
            if !net.signalized[node] || net.in_edges[node].is_empty() {
                continue;
            }
            let groups = split_two_phases(net, node);
            let y: Vec<f64> = groups
                .iter()
                .map(|g| {
                    g.iter()
                        .map(|&e| p.design_y(&net.edges[e].highway))
                        .fold(0.0, f64::max)
                })
                .collect();
            plans.push(webster_plan(
                node,
                groups,
                &y,
                None,
                &p.signals,
                PlanSource::Reconstructed,
            )?);
        }
        Self::from_plans(net.edges.len(), plans)
    }

    /// Part de vert effectif de l'arete `e` sur [t, t + dt) (1 sans feu).
    pub fn green_fraction(&self, e: usize, t: f64, dt: f64) -> f64 {
        match self.edge_signal[e] {
            None => 1.0,
            Some((pi, k)) => self.plans[pi as usize].green_fraction(k as usize, t, dt),
        }
    }

    /// Vert effectif pour l'arete `e` a l'instant `t` (toujours vert sans feu).
    pub fn is_green(&self, e: usize, t: f64) -> bool {
        match self.edge_signal[e] {
            None => true,
            Some((pi, k)) => self.plans[pi as usize].is_green(k as usize, t),
        }
    }

    /// H10 : une ligne par branche entrante (arete entrante) de chaque noeud a feux du reseau,
    /// avec la phase qui la sert et sa part de vert effectif. Une branche d'un noeud a feux sans
    /// rattachement a une phase de ce noeud sort avec `phase = None` (« sans phase »).
    pub fn audit(&self, net: &Network) -> Vec<BranchAudit> {
        let mut plan_of = vec![None; net.node_ids.len()];
        for (pi, p) in self.plans.iter().enumerate() {
            plan_of[p.node] = Some(pi);
        }
        let mut rows = Vec::new();
        for (node, pi) in plan_of.iter().enumerate() {
            if !net.signalized[node] {
                continue;
            }
            let plan = pi.map(|pi| &self.plans[pi]);
            for &e in &net.in_edges[node] {
                let served = match (plan, self.edge_signal[e]) {
                    (Some(p), Some((pi, k))) if self.plans[pi as usize].node == p.node => {
                        Some(k as usize)
                    }
                    _ => None,
                };
                rows.push(BranchAudit {
                    node,
                    edge: e,
                    n_branches: net.in_edges[node].len(),
                    n_phases: plan.map_or(0, |p| p.phases.len()),
                    n_phases_servies: plan.map_or(0, |p| {
                        p.phases.iter().filter(|ph| !ph.edges.is_empty()).count()
                    }),
                    cycle_s: plan.map(|p| p.cycle_s),
                    phase: served,
                    green_s: served.and_then(|k| plan.map(|p| p.phases[k].green_s)),
                    eff_green_s: served.and_then(|k| plan.map(|p| p.effective_green(k))),
                });
            }
        }
        rows
    }
}

/// H10 : audit d'une branche entrante d'un noeud a feux (`SignalTable::audit`).
#[derive(Debug, Clone, PartialEq)]
pub struct BranchAudit {
    pub node: usize,
    pub edge: usize,
    /// Nombre de branches entrantes du noeud.
    pub n_branches: usize,
    /// Phases du plan (dont phases pietonnes sans arete) ; 0 si le noeud n'a pas de plan.
    pub n_phases: usize,
    /// Phases du plan qui servent au moins une arete.
    pub n_phases_servies: usize,
    pub cycle_s: Option<f64>,
    /// Phase qui sert la branche ; None = branche sans phase.
    pub phase: Option<usize>,
    /// Vert affiche et vert effectif de la phase (s).
    pub green_s: Option<f64>,
    pub eff_green_s: Option<f64>,
}

impl BranchAudit {
    /// Part de vert effectif g / C (None sans phase).
    pub fn green_share(&self) -> Option<f64> {
        Some(self.eff_green_s? / self.cycle_s?)
    }
}
