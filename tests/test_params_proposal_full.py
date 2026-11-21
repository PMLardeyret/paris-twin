"""L4 : la proposition complète des paramètres moteur se parse et chaque valeur porte sa source.

Vérifie, sur `docs/params_proposal_full.toml` :
- le fichier et le bloc DEBUT/FIN se parsent (tomllib) et sont identiques (l'annexe n'a que des
  commentaires) ; sections = [vehicle], [supply], [signals], [engine], [adaptation] ;
- chaque clé est précédée d'un bloc de commentaires avec exactement une ligne « # SOURCE : »,
  « # SOURCE A VERIFIER : » ou « # DECISION PM : » ; les quatre décisions PM sont étiquetées comme
  telles (validator, L1_L4_H11_validation_v1) ;
- l'écart à la fixture est déclaré : ligne « # FIXTURE : <valeur> » ou « # FIXTURE : absente », sinon
  la valeur est celle de la fixture ; toute clé de la fixture est proposée ;
- le temps perdu suit la dérivation HCM corrigée par le validator K1 : tL = l1 + (Y + AR) - e ;
- l'ajout à `data/params.toml` (lu, jamais écrit) ne crée pas de table en double.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = ROOT / "docs" / "params_proposal_full.toml"
FIXTURE = ROOT / "engine" / "core" / "tests" / "data" / "params_v1.json"
PARAMS = ROOT / "data" / "params.toml"
SECTIONS = {"vehicle", "supply", "signals", "engine", "adaptation"}

HEADER = re.compile(r"^\[([a-z_.]+)\]\s*$")
KEY = re.compile(r"^([a-z_]+) = (.+)$")
SOURCE = re.compile(r"^# (SOURCE A VERIFIER|SOURCE|DECISION PM) : \S")
FIXTURE_LINE = re.compile(r"^# FIXTURE : (.+)$")


def _texte() -> str:
    return PROPOSAL.read_text(encoding="utf-8")


def _bloc(txt: str) -> str:
    debut = txt.index("# ----- DEBUT")
    return txt[debut : txt.index("# ----- FIN")]


def _sans_meta(d: dict) -> dict:
    return {k: (_sans_meta(v) if isinstance(v, dict) else v) for k, v in d.items() if k[0] != "_"}


def _cles_commentees(bloc: str) -> list[tuple[tuple[str, ...], str, list[str]]]:
    """(chemin de table, clé, commentaires collés au-dessus) pour chaque clé du bloc."""
    table: tuple[str, ...] = ()
    comm: list[str] = []
    out = []
    for ligne in bloc.splitlines():
        if ligne.startswith("#"):
            comm.append(ligne)
            continue
        if m := HEADER.match(ligne):
            table, comm = tuple(m.group(1).split(".")), []
        elif m := KEY.match(ligne):
            out.append((table, m.group(1), comm))
            comm = []
        else:
            assert ligne.strip() == "", f"ligne inattendue : {ligne!r}"
            comm = []
    return out


def _get(d: dict, chemin: tuple[str, ...]):
    for k in chemin:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def test_toml_parse_et_bloc_autonome():
    txt = _texte()
    complet = tomllib.loads(txt)
    assert tomllib.loads(_bloc(txt)) == complet
    assert set(complet) == SECTIONS


def test_chaque_valeur_a_une_source_et_son_ecart_fixture():
    prop = tomllib.loads(_texte())
    fix = _sans_meta(json.loads(FIXTURE.read_text(encoding="utf-8")))
    cles = _cles_commentees(_bloc(_texte()))
    # Toutes les valeurs du TOML sont des clés commentées (aucune ligne de clé manquée).
    assert len(cles) == sum(
        1 for s in prop.values() for v in s.values() for _ in (v if isinstance(v, dict) else [v])
    )
    for table, cle, comm in cles:
        nom = ".".join((*table, cle))
        sources = [c for c in comm if SOURCE.match(c)]
        assert len(sources) == 1, f"{nom} : {len(sources)} ligne(s) SOURCE"
        decl = [m.group(1) for c in comm if (m := FIXTURE_LINE.match(c))]
        assert len(decl) <= 1, nom
        val = _get(prop, (*table, cle))
        val_fix = _get(fix, (*table, cle))
        if not decl:
            assert val_fix is not None and val == val_fix, (
                f"{nom} : diffère de la fixture sans le dire"
            )
        elif decl[0] == "absente":
            assert val_fix is None, f"{nom} : présente dans la fixture"
        else:
            attendu = tomllib.loads(f"v = {decl[0]}")["v"]
            assert val_fix == attendu and val != val_fix, f"{nom} : écart fixture mal déclaré"


def test_toutes_les_cles_de_la_fixture_sont_proposees():
    prop = tomllib.loads(_texte())
    fix = _sans_meta(json.loads(FIXTURE.read_text(encoding="utf-8")))
    assert set(fix) == SECTIONS
    for s, d in fix.items():
        for k, v in d.items():
            assert k in prop[s], f"{s}.{k}"
            if isinstance(v, dict):
                assert set(v) == set(prop[s][k]), f"{s}.{k}"


def test_decisions_pm_etiquetees():
    cles = _cles_commentees(_bloc(_texte()))
    etiq = {
        ".".join((*t, k)): next(m.group(1) for c in comm if (m := SOURCE.match(c)))
        for t, k, comm in cles
    }
    decisions = {k for k, v in etiq.items() if v == "DECISION PM"}
    assert decisions == {
        "engine.stuck_time_s",
        "adaptation.reassign_frac",
        "adaptation.flow_convergence",
        "adaptation.p_guided_values",
    }
    assert sum(v == "SOURCE" for v in etiq.values()) == 3
    assert sum(v == "SOURCE A VERIFIER" for v in etiq.values()) == 19


def test_temps_perdu_derivation_hcm():
    # HCM (via validator K1) : l1 = 2 s au démarrage, e = 2 s d'extension du vert effectif.
    l1, e = 2.0, 2.0
    s = tomllib.loads(_texte())["signals"]
    assert s["lost_time_per_phase_s"] == l1 + s["yellow_s"] + s["all_red_s"] - e == 5.0


def test_ajout_a_params_toml_sans_table_en_double():
    actuel = tomllib.loads(PARAMS.read_text(encoding="utf-8"))
    prop = tomllib.loads(_texte())
    communes = SECTIONS & set(actuel)
    # Soit rien n'est encore recopié, soit la recopie est fidèle (après l'ajout par PM).
    assert not communes or all(actuel[s] == prop[s] for s in SECTIONS), sorted(communes)
