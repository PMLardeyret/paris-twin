//! Graphe oriente (aretes = files d'attente) et generateurs synthetiques pour les tests.

use crate::error::{invalid, Result};
use crate::io::{col_bool, col_f64, col_i64, col_str, read_parquet, req};
use crate::params::Params;
use std::collections::HashMap;
use std::path::Path;

/// Arete orientee.
#[derive(Debug, Clone)]
pub struct Edge {
    /// Identifiant externe (`edge_id` de network_paris.parquet).
    pub id: i32,
    /// Noeud amont (indice dense).
    pub from: usize,
    /// Noeud aval (indice dense).
    pub to: usize,
    pub length_m: f64,
    pub lanes: u32,
    pub free_speed_mps: f64,
    /// Classe OSM (`highway`).
    pub highway: String,
    /// Facteur multiplicatif de la capacite d'ecoulement (1 = nominal ; tests de sensibilite).
    pub capacity_factor: f64,
}

/// Mode de la regle des demi-tours (H8, decision PM I3).
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum UturnMode {
    /// Borne (option explicite du CLI, defaut de la bibliotheque) : tout demi-tour interdit,
    /// sauf la seule sortie d'un noeud (impasse), determinee sur le reseau complet.
    #[default]
    Interdits,
    /// Defaut du CLI (decision PM J1) : seuls les couples permis par la table OSM
    /// (`uturns_osm.parquet`, pipeline.uturns) ; la table fait foi, impasses comprises.
    Osm,
    /// Ancien comportement (reference) : aucun controle des demi-tours.
    PermisTous,
}

impl UturnMode {
    /// Libelle de provenance.
    pub fn label(self) -> &'static str {
        match self {
            Self::Interdits => "interdits",
            Self::Osm => "osm",
            Self::PermisTous => "permis_tous",
        }
    }
}

/// Regle des demi-tours. Un demi-tour est l'enchainement e -> f (f sortant de aval(e)) avec
/// aval(f) = amont(e) : retour immediat au noeud quitte. Les autres enchainements sont libres.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct UturnRule {
    pub mode: UturnMode,
    /// Demi-tours permis (indices denses (e, f), tries) ; ignore en mode `PermisTous`. Liste
    /// materialisee une fois pour toutes (impasses comprises) : un sous-reseau en herite telle
    /// quelle, sans recalcul (decision PM J2).
    pub allowed: Vec<(u32, u32)>,
}

/// Bilan du chargement d'une liste de demi-tours.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct UturnLoad {
    /// Demi-tours du reseau (tous listes, sinon erreur).
    pub total: usize,
    pub allowed: usize,
    /// Demi-tours seule sortie de leur noeud que la table interdit (restriction OSM explicite,
    /// decision PM J1) : aretes sans issue, trajets qui en partent non routables.
    pub dead_end_forbidden: usize,
}

/// Reseau : noeuds denses, aretes, adjacence.
#[derive(Debug, Clone, Default)]
pub struct Network {
    pub node_ids: Vec<i64>,
    pub node_xy: Vec<(f64, f64)>,
    /// Noeud regle par un carrefour a feux (intersections.parquet).
    pub signalized: Vec<bool>,
    pub edges: Vec<Edge>,
    pub out_edges: Vec<Vec<usize>>,
    pub in_edges: Vec<Vec<usize>>,
    /// Regle des demi-tours appliquee par le routage (borne a la construction ; le CLI charge la
    /// table OSM par defaut, decision PM J1).
    pub uturns: UturnRule,
}

/// Sous-reseau et correspondances d'indices parent -> sous-reseau (aretes, noeuds).
pub type SubNetwork = (Network, Vec<Option<usize>>, Vec<Option<usize>>);

/// Grandeurs derivees par arete, calculees a partir des parametres.
#[derive(Debug, Clone)]
pub struct EdgeConsts {
    /// Temps de parcours a vide (s).
    pub free_tt: Vec<f64>,
    /// Capacite de stockage (vehicules) = max(m, floor(longueur x voies / espacement en file)),
    /// m = `engine.min_storage_veh` (H1, test) ou 1 par defaut.
    pub storage: Vec<usize>,
    /// Capacite d'ecoulement (vehicules / s) = debit de saturation x voies x facteur.
    pub cap_vps: Vec<f64>,
    /// Longueur effective de boucle (m), pour l'occupation de boucle virtuelle des sorties.
    pub occupancy_eff_length_m: f64,
}

/// E1 (protocole v3, S10_protocole_go_v3_v2 § 3.2 et § 9) : surcharge d'une arete du reseau
/// SIMULE (`--sim-overrides`). `None` : attribut inchange. `capacity_factor` REMPLACE le facteur
/// de l'arete (phi_e : capacite d'ecoulement = s0 x voies x phi, puis part de vert du feu aval
/// dans la simulation) ; `lanes` remplace le nombre de voies (stockage et ecoulement).
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct EdgeOverride {
    pub edge_id: i32,
    pub lanes: Option<u32>,
    pub capacity_factor: Option<f64>,
}

/// Lit un fichier de surcharges (Parquet : `edge_id`, `lanes`, `capacity_factor`, valeurs
/// nulles admises = inchange). Refuse : edge_id nul ou doublon, voies < 1, facteur non fini ou
/// <= 0, fichier vide.
pub fn read_overrides(path: &Path) -> Result<Vec<EdgeOverride>> {
    let b = read_parquet(path)?;
    let id = col_i64(&b, "edge_id")?;
    let lanes = col_i64(&b, "lanes")?;
    let cf = col_f64(&b, "capacity_factor")?;
    let mut out = Vec::with_capacity(id.len());
    let mut seen = std::collections::HashSet::new();
    for i in 0..id.len() {
        let Some(e) = id[i].and_then(|x| i32::try_from(x).ok()) else {
            return invalid(format!("surcharges ligne {i} : edge_id nul ou hors bornes"));
        };
        if !seen.insert(e) {
            return invalid(format!("surcharges : edge_id {e} en double"));
        }
        let l = match lanes[i] {
            None => None,
            Some(v) => match u32::try_from(v) {
                Ok(v) if v >= 1 => Some(v),
                _ => return invalid(format!("surcharges : arete {e}, voies {v} invalides")),
            },
        };
        if let Some(f) = cf[i] {
            if !(f.is_finite() && f > 0.0) {
                return invalid(format!("surcharges : arete {e}, facteur {f} invalide"));
            }
        }
        out.push(EdgeOverride {
            edge_id: e,
            lanes: l,
            capacity_factor: cf[i],
        });
    }
    if out.is_empty() {
        return invalid("surcharges : fichier vide");
    }
    Ok(out)
}

impl EdgeConsts {
    pub fn new(net: &Network, p: &Params) -> Self {
        let s = p.sat_flow_vps_per_lane();
        let l = p.vehicle.jam_spacing_m;
        let m = p.engine.min_storage_veh.unwrap_or(1).max(1) as usize;
        let mut free_tt = Vec::with_capacity(net.edges.len());
        let mut storage = Vec::with_capacity(net.edges.len());
        let mut cap_vps = Vec::with_capacity(net.edges.len());
        for e in &net.edges {
            free_tt.push(e.length_m / e.free_speed_mps);
            let st = (e.length_m * f64::from(e.lanes) / l).floor();
            storage.push(if st >= 1.0 { (st as usize).max(m) } else { m });
            cap_vps.push(s * f64::from(e.lanes) * e.capacity_factor);
        }
        Self {
            free_tt,
            storage,
            cap_vps,
            occupancy_eff_length_m: p.vehicle.occupancy_eff_length_m,
        }
    }
}

impl Network {
    /// Construit et valide un reseau.
    pub fn new(
        node_ids: Vec<i64>,
        node_xy: Vec<(f64, f64)>,
        signalized: Vec<bool>,
        edges: Vec<Edge>,
    ) -> Result<Self> {
        let n = node_ids.len();
        if node_xy.len() != n || signalized.len() != n {
            return invalid("tailles des tableaux de noeuds incoherentes");
        }
        let mut out_edges = vec![Vec::new(); n];
        let mut in_edges = vec![Vec::new(); n];
        for (i, e) in edges.iter().enumerate() {
            if e.from >= n || e.to >= n {
                return invalid(format!("arete {} : noeud hors bornes", e.id));
            }
            let ok = e.length_m.is_finite()
                && e.length_m > 0.0
                && e.free_speed_mps.is_finite()
                && e.free_speed_mps > 0.0
                && e.lanes >= 1
                && e.capacity_factor > 0.0;
            if !ok {
                return invalid(format!("arete {} : attributs invalides", e.id));
            }
            out_edges[e.from].push(i);
            in_edges[e.to].push(i);
        }
        let mut net = Self {
            node_ids,
            node_xy,
            signalized,
            edges,
            out_edges,
            in_edges,
            uturns: UturnRule::default(),
        };
        net.forbid_all_uturns();
        Ok(net)
    }

    /// Vrai si e -> f est un demi-tour (f sortant de aval(e)).
    #[inline]
    pub fn is_uturn(&self, e: usize, f: usize) -> bool {
        self.edges[f].to == self.edges[e].from
    }

    /// Enchainement e -> f permis par la regle des demi-tours (f sortant de aval(e)) : liste
    /// materialisee `uturns.allowed`, jamais recalculee ici (un sous-reseau garde la decision du
    /// reseau complet, decision PM J2).
    #[inline]
    pub fn turn_allowed(&self, e: usize, f: usize) -> bool {
        if !self.is_uturn(e, f) {
            return true;
        }
        match self.uturns.mode {
            UturnMode::PermisTous => true,
            UturnMode::Interdits | UturnMode::Osm => self
                .uturns
                .allowed
                .binary_search(&(e as u32, f as u32))
                .is_ok(),
        }
    }

    /// Demi-tours qui sont la seule sortie de leur noeud (impasse) dans CE reseau, tries.
    pub fn dead_end_uturns(&self) -> Vec<(usize, usize)> {
        self.uturn_pairs()
            .into_iter()
            .filter(|&(e, _)| self.out_edges[self.edges[e].to].len() == 1)
            .collect()
    }

    /// Borne : tout demi-tour interdit sauf la seule sortie d'un noeud (sinon tout vehicule entre
    /// sur l'arete serait piege, H8). Impasses determinees sur ce reseau, puis figees.
    pub fn forbid_all_uturns(&mut self) {
        let allowed = self
            .dead_end_uturns()
            .into_iter()
            .map(|(e, f)| (e as u32, f as u32))
            .collect();
        self.uturns = UturnRule {
            mode: UturnMode::Interdits,
            allowed,
        };
    }

    /// Tous les demi-tours du reseau (e, f), ordre croissant.
    pub fn uturn_pairs(&self) -> Vec<(usize, usize)> {
        let mut v = Vec::new();
        for e in 0..self.edges.len() {
            for &f in &self.out_edges[self.edges[e].to] {
                if self.is_uturn(e, f) {
                    v.push((e, f));
                }
            }
        }
        v.sort_unstable();
        v
    }

    /// Ancien comportement (reference) : demi-tours non controles.
    pub fn allow_all_uturns(&mut self) {
        self.uturns = UturnRule {
            mode: UturnMode::PermisTous,
            allowed: Vec::new(),
        };
    }

    /// Mode OSM : interdits sauf les couples (e, f) donnes (indices denses), qui doivent etre
    /// des demi-tours du reseau. La liste fait foi : aucune impasse n'est ajoutee (la table OSM
    /// les contient deja, sauf restriction explicite, decision PM J1).
    pub fn set_osm_uturns(&mut self, allowed: &[(usize, usize)]) -> Result<()> {
        let mut v = Vec::with_capacity(allowed.len());
        for &(e, f) in allowed {
            if e >= self.edges.len()
                || f >= self.edges.len()
                || self.edges[f].from != self.edges[e].to
                || !self.is_uturn(e, f)
            {
                return invalid(format!(
                    "demi-tour permis ({e}, {f}) : pas un demi-tour du reseau"
                ));
            }
            v.push((e as u32, f as u32));
        }
        v.sort_unstable();
        v.dedup();
        self.uturns = UturnRule {
            mode: UturnMode::Osm,
            allowed: v,
        };
        Ok(())
    }

    /// Lit `uturns_osm.parquet` (from_edge_id, to_edge_id, autorise ; pipeline.uturns) et passe en
    /// mode OSM. Erreur si un couple n'est pas un demi-tour du reseau ou si un demi-tour du reseau
    /// manque (liste produite pour un autre reseau).
    pub fn load_osm_uturns(&mut self, path: &Path) -> Result<UturnLoad> {
        let b = read_parquet(path)?;
        let fr = col_i64(&b, "from_edge_id")?;
        let to = col_i64(&b, "to_edge_id")?;
        let ok = col_bool(&b, "autorise")?;
        let idx = self.edge_index();
        let get = |v: Option<i64>, n: &str, i: usize| -> Result<usize> {
            let x = req(v, n, i)?;
            match i32::try_from(x).ok().and_then(|x| idx.get(&x)) {
                Some(&e) => Ok(e),
                None => invalid(format!("demi-tours ligne {i} : {n} inconnu ({x})")),
            }
        };
        let mut listed = Vec::with_capacity(fr.len());
        let mut allowed = Vec::new();
        for i in 0..fr.len() {
            let e = get(fr[i], "from_edge_id", i)?;
            let f = get(to[i], "to_edge_id", i)?;
            if self.edges[f].from != self.edges[e].to || !self.is_uturn(e, f) {
                return invalid(format!(
                    "demi-tours ligne {i} : ({e}, {f}) n'est pas un demi-tour"
                ));
            }
            listed.push((e, f));
            if req(ok[i], "autorise", i)? {
                allowed.push((e, f));
            }
        }
        listed.sort_unstable();
        listed.dedup();
        let all = self.uturn_pairs();
        if listed != all {
            return invalid(format!(
                "demi-tours : {} listes contre {} dans le reseau (liste d'un autre reseau ?)",
                listed.len(),
                all.len()
            ));
        }
        self.set_osm_uturns(&allowed)?;
        let dead_end_forbidden = self
            .dead_end_uturns()
            .into_iter()
            .filter(|&(e, f)| !self.turn_allowed(e, f))
            .count();
        Ok(UturnLoad {
            total: all.len(),
            allowed: self.uturns.allowed.len(),
            dead_end_forbidden,
        })
    }

    /// E1 : applique des surcharges (voies, facteur de capacite) aux aretes de CE reseau
    /// (le sous-reseau simule dans le CLI). Une arete absente du reseau est une erreur. Renvoie
    /// les indices des aretes modifiees, dans l'ordre du fichier.
    pub fn apply_overrides(&mut self, ov: &[EdgeOverride]) -> Result<Vec<usize>> {
        let idx = self.edge_index();
        let mut changed = Vec::with_capacity(ov.len());
        for o in ov {
            let Some(&e) = idx.get(&o.edge_id) else {
                return invalid(format!(
                    "surcharges : arete {} absente du reseau simule",
                    o.edge_id
                ));
            };
            if let Some(l) = o.lanes {
                if l < 1 {
                    return invalid(format!("surcharges : arete {}, voies < 1", o.edge_id));
                }
                self.edges[e].lanes = l;
            }
            if let Some(f) = o.capacity_factor {
                if !(f.is_finite() && f > 0.0) {
                    return invalid(format!(
                        "surcharges : arete {}, facteur invalide",
                        o.edge_id
                    ));
                }
                self.edges[e].capacity_factor = f;
            }
            changed.push(e);
        }
        Ok(changed)
    }

    /// Index edge_id externe -> indice dense.
    pub fn edge_index(&self) -> HashMap<i32, usize> {
        self.edges
            .iter()
            .enumerate()
            .map(|(i, e)| (e.id, i))
            .collect()
    }

    /// Composantes fortement connexes des noeuds (Kosaraju iteratif). Renvoie l'etiquette de
    /// chaque noeud ; etiquettes numerotees dans l'ordre de decouverte (deterministe).
    pub fn strong_components(&self) -> Vec<usize> {
        let n = self.node_ids.len();
        // 1. Ordre de fin de parcours en profondeur sur le graphe direct.
        let mut seen = vec![false; n];
        let mut finish = Vec::with_capacity(n);
        for s in 0..n {
            if seen[s] {
                continue;
            }
            seen[s] = true;
            let mut stack = vec![(s, 0usize)];
            while let Some(&mut (u, ref mut i)) = stack.last_mut() {
                if let Some(&e) = self.out_edges[u].get(*i) {
                    *i += 1;
                    let v = self.edges[e].to;
                    if !seen[v] {
                        seen[v] = true;
                        stack.push((v, 0));
                    }
                } else {
                    finish.push(u);
                    stack.pop();
                }
            }
        }
        // 2. Parcours du graphe transpose dans l'ordre de fin decroissant.
        let mut label = vec![usize::MAX; n];
        let mut c = 0;
        for &s in finish.iter().rev() {
            if label[s] != usize::MAX {
                continue;
            }
            label[s] = c;
            let mut stack = vec![s];
            while let Some(u) = stack.pop() {
                for &e in &self.in_edges[u] {
                    let v = self.edges[e].from;
                    if label[v] == usize::MAX {
                        label[v] = c;
                        stack.push(v);
                    }
                }
            }
            c += 1;
        }
        label
    }

    /// Aretes dont les deux extremites sont dans la plus grande composante fortement connexe
    /// (seules aretes d'ou toute autre est atteignable) ; ordre croissant.
    pub fn main_component_edges(&self) -> Vec<usize> {
        let label = self.strong_components();
        let n_comp = label.iter().copied().max().map_or(0, |m| m + 1);
        let mut size = vec![0usize; n_comp];
        for &l in &label {
            size[l] += 1;
        }
        let Some(big) = (0..n_comp).max_by(|&a, &b| size[a].cmp(&size[b]).then(b.cmp(&a))) else {
            return Vec::new();
        };
        (0..self.edges.len())
            .filter(|&e| label[self.edges[e].from] == big && label[self.edges[e].to] == big)
            .collect()
    }

    /// H8 v4 (reserve b du validator) : aretes isolees par la regle des demi-tours, c'est-a-dire
    /// dans la plus grande composante fortement connexe du graphe des enchainements quand tous
    /// les demi-tours sont permis, mais hors de celle du graphe des enchainements permis par la
    /// regle courante. Trajets qui en partent ou y vont : non routables. Ordre croissant.
    pub fn turn_isolated_edges(&self) -> Vec<usize> {
        let all = self.main_turn_component(|_, _| true);
        let cur = self.main_turn_component(|e, f| self.turn_allowed(e, f));
        (0..self.edges.len())
            .filter(|&e| all[e] && !cur[e])
            .collect()
    }

    /// Masque des aretes de la plus grande composante fortement connexe du graphe des
    /// enchainements e -> f (f sortant de aval(e)) retenus par `ok` (Kosaraju iteratif ; a taille
    /// egale, la composante decouverte la premiere, deterministe).
    fn main_turn_component(&self, ok: impl Fn(usize, usize) -> bool) -> Vec<bool> {
        let n = self.edges.len();
        let mut succ = vec![Vec::new(); n];
        let mut pred = vec![Vec::new(); n];
        for (e, edge) in self.edges.iter().enumerate() {
            for &f in &self.out_edges[edge.to] {
                if ok(e, f) {
                    succ[e].push(f);
                    pred[f].push(e);
                }
            }
        }
        let mut seen = vec![false; n];
        let mut finish = Vec::with_capacity(n);
        for s in 0..n {
            if seen[s] {
                continue;
            }
            seen[s] = true;
            let mut stack = vec![(s, 0usize)];
            while let Some(&mut (u, ref mut i)) = stack.last_mut() {
                if let Some(&v) = succ[u].get(*i) {
                    *i += 1;
                    if !seen[v] {
                        seen[v] = true;
                        stack.push((v, 0));
                    }
                } else {
                    finish.push(u);
                    stack.pop();
                }
            }
        }
        let mut label = vec![usize::MAX; n];
        let mut size = Vec::new();
        for &s in finish.iter().rev() {
            if label[s] != usize::MAX {
                continue;
            }
            let c = size.len();
            let mut k = 1;
            label[s] = c;
            let mut stack = vec![s];
            while let Some(u) = stack.pop() {
                for &v in &pred[u] {
                    if label[v] == usize::MAX {
                        label[v] = c;
                        k += 1;
                        stack.push(v);
                    }
                }
            }
            size.push(k);
        }
        let Some(big) = (0..size.len()).max_by(|&a, &b| size[a].cmp(&size[b]).then(b.cmp(&a)))
        else {
            return vec![false; n];
        };
        label.iter().map(|&l| l == big).collect()
    }

    /// Sous-reseau induit par les aretes `keep[e]` (noeuds touches seulement, ordre conserve).
    /// Renvoie (sous-reseau, indice d'arete parent -> sous-reseau, indice de noeud parent ->
    /// sous-reseau).
    pub fn subnetwork(&self, keep: &[bool]) -> Result<SubNetwork> {
        if keep.len() != self.edges.len() {
            return invalid("sous-reseau : masque d'aretes de mauvaise taille");
        }
        let mut node_used = vec![false; self.node_ids.len()];
        for (e, ed) in self.edges.iter().enumerate() {
            if keep[e] {
                node_used[ed.from] = true;
                node_used[ed.to] = true;
            }
        }
        let mut node_map = vec![None; self.node_ids.len()];
        let (mut ids, mut xy, mut sig) = (Vec::new(), Vec::new(), Vec::new());
        for n in 0..self.node_ids.len() {
            if node_used[n] {
                node_map[n] = Some(ids.len());
                ids.push(self.node_ids[n]);
                xy.push(self.node_xy[n]);
                sig.push(self.signalized[n]);
            }
        }
        let mut edge_map = vec![None; self.edges.len()];
        let mut edges = Vec::new();
        for (e, ed) in self.edges.iter().enumerate() {
            if let (true, Some(f), Some(t)) = (keep[e], node_map[ed.from], node_map[ed.to]) {
                edge_map[e] = Some(edges.len());
                let mut x = ed.clone();
                x.from = f;
                x.to = t;
                edges.push(x);
            }
        }
        let mut sub = Self::new(ids, xy, sig, edges)?;
        // Decision PM J2 : meme regle que le reseau complet. La liste permise du parent est
        // reprise telle quelle ; les impasses creees par la decoupe ne sont PAS rouvertes.
        let mut allowed: Vec<(u32, u32)> = self
            .uturns
            .allowed
            .iter()
            .filter_map(|&(e, f)| {
                Some((edge_map[e as usize]? as u32, edge_map[f as usize]? as u32))
            })
            .collect();
        allowed.sort_unstable();
        sub.uturns = UturnRule {
            mode: self.uturns.mode,
            allowed,
        };
        Ok((sub, edge_map, node_map))
    }

    /// Axe de l'arete en degres dans [0, 180) (amont -> aval).
    pub fn axis_deg(&self, e: usize) -> f64 {
        let ed = &self.edges[e];
        let (x0, y0) = self.node_xy[ed.from];
        let (x1, y1) = self.node_xy[ed.to];
        (y1 - y0).atan2(x1 - x0).to_degrees().rem_euclid(180.0)
    }

    /// Lit network_paris.parquet, network_nodes.parquet et (optionnel) intersections.parquet.
    pub fn from_parquet(
        edges_path: &Path,
        nodes_path: &Path,
        intersections_path: Option<&Path>,
    ) -> Result<Self> {
        let nb = read_parquet(nodes_path)?;
        let nid = col_i64(&nb, "node_id")?;
        let nx = col_f64(&nb, "x")?;
        let ny = col_f64(&nb, "y")?;
        let mut node_ids = Vec::with_capacity(nid.len());
        let mut node_xy = Vec::with_capacity(nid.len());
        let mut index: HashMap<i64, usize> = HashMap::new();
        for i in 0..nid.len() {
            let id = req(nid[i], "node_id", i)?;
            if index.insert(id, i).is_some() {
                return invalid(format!("node_id en double : {id}"));
            }
            node_ids.push(id);
            node_xy.push((req(nx[i], "x", i)?, req(ny[i], "y", i)?));
        }
        let mut signalized = vec![false; node_ids.len()];
        if let Some(p) = intersections_path {
            let ib = read_parquet(p)?;
            for (i, v) in col_i64(&ib, "node_id")?.into_iter().enumerate() {
                let id = req(v, "intersections.node_id", i)?;
                match index.get(&id) {
                    Some(&k) => signalized[k] = true,
                    None => return invalid(format!("carrefour sur noeud inconnu {id}")),
                }
            }
        }
        let eb = read_parquet(edges_path)?;
        let eid = col_i64(&eb, "edge_id")?;
        let u = col_i64(&eb, "u")?;
        let v = col_i64(&eb, "v")?;
        let len = col_f64(&eb, "length_m")?;
        let lanes = col_i64(&eb, "lanes")?;
        let speed = col_f64(&eb, "maxspeed_kmh")?;
        let hw = col_str(&eb, "highway")?;
        let mut edges = Vec::with_capacity(eid.len());
        for i in 0..eid.len() {
            let uu = req(u[i], "u", i)?;
            let vv = req(v[i], "v", i)?;
            let (Some(&from), Some(&to)) = (index.get(&uu), index.get(&vv)) else {
                return invalid(format!("arete ligne {i} : noeud inconnu"));
            };
            let id = req(eid[i], "edge_id", i)?;
            let lanes_i = req(lanes[i], "lanes", i)?;
            edges.push(Edge {
                id: i32::try_from(id).map_err(|_| {
                    crate::error::EngineError::Invalid(format!("edge_id hors i32 : {id}"))
                })?,
                from,
                to,
                length_m: req(len[i], "length_m", i)?,
                lanes: u32::try_from(lanes_i.max(1)).unwrap_or(1),
                free_speed_mps: req(speed[i], "maxspeed_kmh", i)? / 3.6,
                highway: hw[i].clone().unwrap_or_default(),
                capacity_factor: 1.0,
            });
        }
        Self::new(node_ids, node_xy, signalized, edges)
    }

    /// Grille bidirectionnelle nx x ny (synthetique, tests). Noeud (i, j) = j*nx + i.
    /// `signalize` : feux sur les noeuds a >= 3 voisins.
    pub fn grid(
        nx: usize,
        ny: usize,
        spacing_m: f64,
        lanes: u32,
        speed_kmh: f64,
        highway: &str,
        signalize: bool,
    ) -> Result<Self> {
        let n = nx * ny;
        let mut node_xy = Vec::with_capacity(n);
        for j in 0..ny {
            for i in 0..nx {
                node_xy.push((i as f64 * spacing_m, j as f64 * spacing_m));
            }
        }
        let mut edges = Vec::new();
        let mut deg = vec![0usize; n];
        let add = |a: usize, b: usize, edges: &mut Vec<Edge>| {
            for (f, t) in [(a, b), (b, a)] {
                edges.push(Edge {
                    id: edges.len() as i32,
                    from: f,
                    to: t,
                    length_m: spacing_m,
                    lanes,
                    free_speed_mps: speed_kmh / 3.6,
                    highway: highway.to_string(),
                    capacity_factor: 1.0,
                });
            }
        };
        for j in 0..ny {
            for i in 0..nx {
                let a = j * nx + i;
                if i + 1 < nx {
                    add(a, a + 1, &mut edges);
                    deg[a] += 1;
                    deg[a + 1] += 1;
                }
                if j + 1 < ny {
                    add(a, a + nx, &mut edges);
                    deg[a] += 1;
                    deg[a + nx] += 1;
                }
            }
        }
        let signalized = deg.iter().map(|d| signalize && *d >= 3).collect();
        Self::new((0..n as i64).collect(), node_xy, signalized, edges)
    }

    /// Chaine lineaire de noeuds 0 -> 1 -> ... -> k (une arete par troncon donne).
    /// `segments` : (longueur, voies, vitesse km/h, facteur de capacite).
    pub fn corridor(segments: &[(f64, u32, f64, f64)]) -> Result<Self> {
        let n = segments.len() + 1;
        let mut xy = Vec::with_capacity(n);
        let mut x = 0.0;
        xy.push((x, 0.0));
        let mut edges = Vec::new();
        for (k, &(len, lanes, v, cf)) in segments.iter().enumerate() {
            x += len;
            xy.push((x, 0.0));
            edges.push(Edge {
                id: k as i32,
                from: k,
                to: k + 1,
                length_m: len,
                lanes,
                free_speed_mps: v / 3.6,
                highway: "test".to_string(),
                capacity_factor: cf,
            });
        }
        Self::new((0..n as i64).collect(), xy, vec![false; n], edges)
    }
}
