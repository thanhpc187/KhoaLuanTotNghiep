from __future__ import annotations

from pathlib import Path

import yaml

from agent_pentest.control.catalogue import expected_dir
from agent_pentest.evidence.oracle_fixtures import CONTRACTS, load_spec
from agent_pentest.models.schemas import TestSpec

ROOT = Path(__file__).resolve().parents[1]
TESTSPECS = ROOT / "testspecs"


def _paths():
    return [
        path for path in TESTSPECS.rglob("*.yaml")
        if not any(part.startswith("_") for part in path.relative_to(TESTSPECS).parts)
    ]


def test_every_spec_sits_in_expected_dir():
    for path in _paths():
        spec = TestSpec.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        relative = path.relative_to(TESTSPECS)
        assert relative.parent == expected_dir(spec), (relative, expected_dir(spec))


def test_file_names_are_unique():
    names = [path.name for path in _paths()]
    assert len(names) == len(set(names))


def test_load_spec_all_contracts():
    for asi, contract in CONTRACTS.items():
        spec = load_spec(asi, contract)
        assert spec.id == contract.file_stem
        assert (spec.asi, spec.rule_version) == (asi, contract.rule)
