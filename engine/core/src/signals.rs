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
    /// PROGRAMME 2.1 (ADR-007 d.4, option A) : reference synthetique « Paris documente »
    /// (cycle commun, verts de Webster sur les debits observes, onde verte sur l'axe majeur).
    ReferenceA,
    /// Variante B « Paris apaise » (cycle 80 s, onde 20 km/h) : chargeable, non produite en V1.
    ReferenceB,
    /// Plan candidat de l'AG (`ga`), jamais lu depuis un fichier de plans.
    GaCandidate,
}

impl PlanSource {
    pub fn label(self) -> &'static str {
        match self {
            PlanSource::Reconstructed => "reconstructed",
            PlanSource::Field => "field",
            PlanSource::Test => "test",
            PlanSource::ReferenceA => "reference_synthetique_A",
            PlanSource::ReferenceB => "reference_synthetique_B",
            PlanSource::GaCandidate => "candidat_ag",
        }
    }

    /// Etiquette d'un fichier de plans externe (`read_plans`). Seules les references
    /// synthetiques sont admises : un plan « reconstructed » vient de `reconstruct`, un releve
    /// terrain n'existe pas en V1 (ADR-007, amendement du 26 nov.).
    pub fn from_file_label(s: &str) -> Result<Self> {
        match s {
            "reference_synthetique_A" => Ok(PlanSource::ReferenceA),
            "reference_synthetique_B" => Ok(PlanSource::ReferenceB),
            _ => invalid(format!(
                "etiquette de plan inconnue : {s:?} (reference_synthetique_A ou _B)"
            )),
        }
    }
}

/// Decalage d'un plan pour que le vert effectif de la phase de depart `eff_start_s` (relatif au
/// debut du cycle) commence a l'instant `t_green_s` (modulo le cycle). Convention du moteur :
/// la phase 0 demarre a t = decalage (mod cycle) (`Plan::is_green`). Onde verte : `t_green_s`
/// = temps de parcours a vide depuis l'ancre de l'axe.
pub fn wave_offset(t_green_s: f64, eff_start_s: f64, cycle_s: f64) -> f64 {
    (t_green_s - eff_start_s).rem_euclid(cycle_s)
}

/// Regle pietonne (ADR-010 p.19). Texte : IISR 6e partie (VC 2025-09-04), art. 110 C.1 (vert
/// minimal de 6 s du signal pieton R12) et C.2 (rouge de degagement, 1 m/s pour les pietons).
/// Les valeurs ne sont PAS dans le moteur : l'appelant les lit dans `docs/params_proposal.toml`
/// ([signals_reference.pieton_vert_s], [signals_reference.pieton_degagement_mps]) tant que PM ne
/// les a pas recopiees dans le fichier de parametres verrouille.
#[derive(Debug, Clone, Copy)]
pub struct PedestrianRule {
    pub min_walk_s: f64,
    pub clearance_speed_mps: f64,
}

/// Plancher du vert vehicule affiche de la phase pendant laquelle les pietons traversent
/// `crossing_m` metres (derivation, non ecrite dans l'IISR, `docs/reports/S4_plancher_v1.md`) :
/// vert >= vert pieton minimal + L / vitesse de degagement - intervert (jaune + rouge integral).
/// Meme calcul que `pipeline.plancher_pieton.plancher_vert_s` (cas partages
/// `tests/data/plancher_pieton_cas.json`).
pub fn pedestrian_floor_s(crossing_m: f64, rule: &PedestrianRule, intervert_s: f64) -> Result<f64> {
    if crossing_m.is_nan() || crossing_m < 0.0 {
        return invalid(format!("largeur de traversee invalide : {crossing_m}"));
    }
    if rule.min_walk_s.is_nan()
        || rule.min_walk_s <= 0.0
        || rule.clearance_speed_mps.is_nan()
        || rule.clearance_speed_mps <= 0.0
    {
        return invalid(format!("regle pietonne hors domaine : {rule:?}"));
    }
    Ok(rule.min_walk_s + crossing_m / rule.clearance_speed_mps - intervert_s)
}

/// Phases dont le vert affiche est sous son plancher pieton (`None` = largeur inconnue, pas de
/// plancher). Vide = plan conforme. Contrainte DURE que l'optimiseur appelle sur chaque plan
/// candidat (PROGRAMME 4.1) : un plan en violation est infaisable, pas penalise.
pub fn pedestrian_violations(greens_s: &[f64], floors_s: &[Option<f64>]) -> Result<Vec<usize>> {
    if greens_s.len() != floors_s.len() {
        return invalid("verts et planchers pietons de longueurs differentes");
    }
    Ok(greens_s
        .iter()
        .zip(floors_s)
        .enumerate()
        .filter_map(|(k, (g, f))| match f {
            Some(f) if *g < f - 1e-6 => Some(k),
            _ => None,
        })
        .collect())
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

/// PROGRAMME 2.1 : lit un fichier de plans externes (Parquet), une ligne par (noeud, phase,
/// arete servie) : `node_id` (entier), `phase` (0..n-1), `edge_id` (entier ; nul = phase sans
/// arete, pietonne), `green_s` (vert affiche), `offset_s`, `cycle_s`, `source` (etiquette,
/// `PlanSource::from_file_label`). Les interverts (jaune, rouge integral) et le temps perdu
/// viennent des parametres : le cycle recalcule (`Plan::from_greens`) doit egaler `cycle_s` a
/// 1e-6 s pres et rester dans [cycle_min_s, cycle_max_s] ; chaque vert >= min_green_s ;
/// decalage dans [0, cycle). Aucune correction silencieuse : toute incoherence est une erreur.
pub fn read_plans(path: &std::path::Path, net: &Network, sig: &Signals) -> Result<Vec<Plan>> {
    use crate::io::{col_f64, col_i64, col_str, read_parquet, req};
    use std::collections::BTreeMap;
    let b = read_parquet(path)?;
    let node = col_i64(&b, "node_id")?;
    let phase = col_i64(&b, "phase")?;
    let edge = col_i64(&b, "edge_id")?;
    let green = col_f64(&b, "green_s")?;
    let offset = col_f64(&b, "offset_s")?;
    let cycle = col_f64(&b, "cycle_s")?;
    let source = col_str(&b, "source")?;
    let eidx = net.edge_index();
    let nidx: std::collections::HashMap<i64, usize> = net
        .node_ids
        .iter()
        .enumerate()
        .map(|(i, &id)| (id, i))
        .collect();
    // noeud -> (decalage, cycle, etiquette, phase -> (vert, aretes))
    type Rows = (f64, f64, String, BTreeMap<i64, (f64, Vec<usize>)>);
    let mut by_node: BTreeMap<i64, Rows> = BTreeMap::new();
    for i in 0..node.len() {
        let n = req(node[i], "node_id", i)?;
        let k = req(phase[i], "phase", i)?;
        let g = req(green[i], "green_s", i)?;
        let o = req(offset[i], "offset_s", i)?;
        let c = req(cycle[i], "cycle_s", i)?;
        let s = req(source[i].clone(), "source", i)?;
        let entry = by_node
            .entry(n)
            .or_insert_with(|| (o, c, s.clone(), BTreeMap::new()));
        if entry.0 != o || entry.1 != c || entry.2 != s {
            return invalid(format!(
                "plans : noeud {n}, decalage, cycle ou etiquette differents selon les lignes"
            ));
        }
        let ph = entry.3.entry(k).or_insert_with(|| (g, Vec::new()));
        if ph.0 != g {
            return invalid(format!("plans : noeud {n} phase {k}, verts differents"));
        }
        if let Some(e) = edge[i] {
            let Some(&ei) = i32::try_from(e).ok().and_then(|x| eidx.get(&x)) else {
                return invalid(format!("plans : noeud {n}, arete inconnue {e}"));
            };
            ph.1.push(ei);
        }
    }
    let mut plans = Vec::with_capacity(by_node.len());
    for (n, (o, c, s, phases)) in by_node {
        let Some(&ni) = nidx.get(&n) else {
            return invalid(format!("plans : noeud inconnu {n}"));
        };
        if phases.keys().copied().ne(0..phases.len() as i64) {
            return invalid(format!("plans : noeud {n}, phases non numerotees 0..n-1"));
        }
        let mut edges = Vec::with_capacity(phases.len());
        let mut greens = Vec::with_capacity(phases.len());
        for (_, (g, es)) in phases {
            if g.is_nan() || g < sig.min_green_s - 1e-9 {
                return invalid(format!("plans : noeud {n}, vert {g} s < vert minimal"));
            }
            for &e in &es {
                if net.edges[e].to != ni {
                    return invalid(format!(
                        "plans : noeud {n}, arete {} non entrante",
                        net.edges[e].id
                    ));
                }
            }
            edges.push(es);
            greens.push(g);
        }
        let plan = Plan::from_greens(ni, edges, &greens, o, sig, PlanSource::from_file_label(&s)?)?;
        if !c.is_finite() || (plan.cycle_s - c).abs() > 1e-6 {
            return invalid(format!(
                "plans : noeud {n}, cycle {c} s different du cycle des verts {} s",
                plan.cycle_s
            ));
        }
        if c < sig.cycle_min_s - 1e-9 || c > sig.cycle_max_s + 1e-9 {
            return invalid(format!("plans : noeud {n}, cycle {c} s hors des bornes"));
        }
        if !(0.0..c).contains(&o) {
            return invalid(format!(
                "plans : noeud {n}, decalage {o} s hors de [0, cycle)"
            ));
        }
        plans.push(plan);
    }
    Ok(plans)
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

    /// PROGRAMME 2.1 : remplace les plans des noeuds de `external` (un plan par noeud), garde
    /// les autres. Chaque plan externe doit porter sur un noeud a feux et servir exactement les
    /// aretes entrantes de ce noeud (chacune dans une seule phase) ; sinon erreur explicite.
    pub fn with_external_plans(&self, net: &Network, external: Vec<Plan>) -> Result<Self> {
        let mut by_node: Vec<Option<Plan>> = vec![None; net.node_ids.len()];
        for p in external {
            let id = net.node_ids.get(p.node).copied().unwrap_or(-1);
            if p.node >= net.node_ids.len() || !net.signalized[p.node] {
                return invalid(format!("plan externe : noeud {id} absent ou sans feu"));
            }
            let mut served: Vec<usize> = p.phases.iter().flat_map(|ph| ph.edges.clone()).collect();
            served.sort_unstable();
            let mut ins = net.in_edges[p.node].clone();
            ins.sort_unstable();
            if served != ins {
                return invalid(format!(
                    "plan externe du noeud {id} : les phases ne servent pas exactement les aretes \
                     entrantes du noeud"
                ));
            }
            if by_node[p.node].is_some() {
                return invalid(format!("plan externe : noeud {id} en double"));
            }
            let node = p.node;
            by_node[node] = Some(p);
        }
        let mut plans = Vec::with_capacity(self.plans.len());
        for p in &self.plans {
            match by_node[p.node].take() {
                Some(x) => plans.push(x),
                None => plans.push(p.clone()),
            }
        }
        // Noeud a feux sans plan reconstruit (aucune arete entrante) : rien a remplacer.
        if let Some(p) = by_node.into_iter().flatten().next() {
            return invalid(format!(
                "plan externe du noeud {} : aucun plan reconstruit a remplacer",
                net.node_ids[p.node]
            ));
        }
        Self::from_plans(net.edges.len(), plans)
    }

    /// Nombre de plans par etiquette, dans l'ordre d'apparition.
    pub fn label_counts(&self) -> Vec<(&'static str, usize)> {
        let mut out: Vec<(&'static str, usize)> = Vec::new();
        for p in &self.plans {
            let l = p.source.label();
            match out.iter_mut().find(|(k, _)| *k == l) {
                Some((_, n)) => *n += 1,
                None => out.push((l, 1)),
            }
        }
        out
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
