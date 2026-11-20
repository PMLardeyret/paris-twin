"""Isolation des tests : aucun test ne lit le vrai fichier de split de PM (verrouillé).

Par défaut, le garde-fou voit un fichier absent (tmp). Un test qui a besoin d'un split le fabrique
dans tmp_path et fait `monkeypatch.setattr(sg, "SPLITS", f)` (le garde-fou reste actif).
"""

import pytest

from pipeline import splits_guard as sg


@pytest.fixture(autouse=True)
def _split_hors_donnees_reelles(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(sg, "SPLITS", tmp_path_factory.mktemp("split_absent") / "absent.json")
    monkeypatch.setattr(sg, "DEMAND_STATS", tmp_path_factory.mktemp("stats_absentes") / "s.json")
