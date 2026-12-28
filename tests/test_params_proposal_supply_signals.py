"""K1 : la proposition [supply] / [signals] ne contient aucune valeur inventée.

Chaque clé proposée doit être celle que lit le moteur et porter la valeur de la fixture
`engine/core/tests/data/params_v1.json` (sauf le temps perdu, écart déclaré et figé) ;
chaque clé doit être précédée d'un commentaire
« SOURCE » (origine citée ou « SOURCE A VERIFIER »).
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROPOSAL = ROOT / "docs" / "params_proposal_supply_signals.toml"
FIXTURE = ROOT / "engine" / "core" / "tests" / "data" / "params_v1.json"


def _sans_meta(d: dict) -> dict:
    return {k: (_sans_meta(v) if isinstance(v, dict) else v) for k, v in d.items() if k[0] != "_"}


def test_valeurs_identiques_a_la_fixture():
    prop = tomllib.loads(PROPOSAL.read_text(encoding="utf-8"))
    fix = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert set(prop) == {"supply", "signals"}
    # Seul écart permis, déclaré au-dessus de la clé : 4 s (K1) contre 5 s (fixture, ADR-010 point 7).
    decl = re.findall(
        r"^# FIXTURE : (.+)\n([a-z_]+) = (.+)$", PROPOSAL.read_text(encoding="utf-8"), re.MULTILINE
    )
    assert decl == [("5.0", "lost_time_per_phase_s", "4.0")]
    assert fix["signals"]["lost_time_per_phase_s"] == 5.0
    assert prop["signals"]["lost_time_per_phase_s"] == 4.0
    fix["signals"]["lost_time_per_phase_s"] = 4.0
    for section in ("supply", "signals"):
        assert prop[section] == _sans_meta(fix[section]), section


def test_bloc_a_recopier_autonome_et_source_par_cle():
    txt = PROPOSAL.read_text(encoding="utf-8")
    debut = txt.index("# ----- DEBUT")
    fin = txt.index("# ----- FIN")
    bloc = txt[debut:fin]
    # Le bloc seul est un TOML complet, identique au fichier entier (l'annexe n'a que des commentaires).
    assert tomllib.loads(bloc) == tomllib.loads(txt)
    # Chaque groupe de clés est précédé d'un commentaire qui cite une source ou « SOURCE A VERIFIER ».
    groupe = re.compile(r"((?:^#.*\n)+)((?:^[a-z_]+ = .*\n)+)", re.MULTILINE)
    cles = 0
    for m in groupe.finditer(bloc):
        assert "SOURCE" in m.group(1), m.group(0)
        cles += len(m.group(2).splitlines())
    # Toutes les clés du bloc sont couvertes par un groupe commenté.
    assert cles == len(re.findall(r"^[a-z_]+ = ", bloc, re.MULTILINE)) == 3 + 7 + 6
