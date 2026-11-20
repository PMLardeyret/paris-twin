"""tools/verif_fuite_split.py : passe sur la proposition réelle, échoue sur une fuite injectée."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("vfs", ROOT / "tools" / "verif_fuite_split.py")
vfs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vfs)
PROP = ROOT / "results" / "split_proposal" / "splits_proposal.json"


def test_milieu_polyligne():
    assert vfs.milieu([[0, 0], [10, 0]]) == (5.0, 0.0)
    assert vfs.milieu([[0, 0], [10, 0], [10, 10]]) == (10.0, 0.0)  # 10 sur 20 m
    assert vfs.milieu([[3, 4], [3, 4]]) == (3.0, 4.0)


@pytest.fixture(scope="module")
def reel():
    if not PROP.exists() or not (vfs.PROC / "sensor_edges.parquet").exists():
        pytest.skip("proposition ou données absentes")
    return json.loads(PROP.read_text(encoding="utf-8"))


def test_passe_sur_la_proposition(reel, capsys):
    assert vfs.main([str(PROP)]) == 0
    assert "TOUS LES CONTROLES PASSENT" in capsys.readouterr().out


def test_detecte_une_fuite_injectee(reel, tmp_path, capsys):
    plis = {k: list(v) for k, v in reel["stations"]["plis"].items()}
    moitie, plis["1"] = plis["1"][:40], plis["1"][40:]  # coupe les groupes du pli 1
    plis["2"] += moitie
    reel["stations"]["plis"] = plis
    f = tmp_path / "mut.json"
    f.write_text(json.dumps(reel), encoding="utf-8")
    assert vfs.main([str(f)]) == 1
    assert "ECHEC" in capsys.readouterr().out
