"""Format CSV de l'appli de relevé (tools/survey/index.html) : colonnes du skill field-survey."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parents[1] / "tools" / "survey" / "index.html"
COLS = "intersection_id,approach,signal_head,event,timestamp_utc,period,cycle_index,note"
ISO_MS = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$")


def _core() -> str:
    m = re.search(r"// BEGIN_CORE\n(.*?)// END_CORE", HTML.read_text(encoding="utf-8"), re.DOTALL)
    assert m, "bloc BEGIN_CORE/END_CORE absent"
    return m.group(1)


def test_colonnes_declarees():
    m = re.search(r"CSV_COLUMNS = \[(.*?)\]", _core())
    assert m
    assert ",".join(re.findall(r'"(\w+)"', m.group(1))) == COLS
    ev = re.search(r"EVENTS = \[(.*?)\]", _core())
    assert ev
    assert re.findall(r'"(\w+)"', ev.group(1)) == ["green", "amber", "red", "veh_pass"]


def test_page_hors_ligne():
    txt = HTML.read_text(encoding="utf-8")
    assert not re.search(r"(src|href)=[\"']https?:", txt)
    assert "try { localStorage" in txt or "try { var s = localStorage" in txt


@pytest.mark.skipif(shutil.which("node") is None, reason="node absent")
def test_export_node():
    script = (
        _core()
        + 'var ev=[{intersection_id:"I1",approach:"N",signal_head:"1",event:"green",'
        + 'timestamp_utc:isoMs(1700000000123),period:"creux",cycle_index:1,note:""},'
        + '{intersection_id:"I1",approach:"N, rue",signal_head:"1",event:"red",'
        + 'timestamp_utc:isoMs(1700000030007),period:"creux",cycle_index:1,note:"bus \\"prio\\""}];'
        + "process.stdout.write(JSON.stringify(buildCsv(ev)));"
    )
    out = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, check=True, timeout=30
    ).stdout
    lines = json.loads(out).split("\n")
    assert lines[0] == COLS
    assert lines[1] == "I1,N,1,green,2023-11-14T22:13:20.123Z,creux,1,"
    assert lines[2] == 'I1,"N, rue",1,red,2023-11-14T22:13:50.007Z,creux,1,"bus ""prio"""'
    assert ISO_MS.match(lines[1].split(",")[4])
    assert lines[3] == ""
