import json
import os
from pathlib import Path

import pytest

from furniture_core import load_catalog, load_yaml

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = Path(__file__).resolve().parent / "golden"
SEEDS = sorted(p.stem for p in (ROOT / "designs").glob("*.yaml"))


@pytest.fixture(scope="session")
def catalog():
    return load_catalog(ROOT / "catalog")


@pytest.fixture
def doc(request):
    return load_yaml(ROOT / "designs" / f"{request.param}.yaml")


def load_seed(slug):
    return load_yaml(ROOT / "designs" / f"{slug}.yaml")


def assert_golden(name, data):
    """Compare with tests/golden/<name>.json. UPDATE_GOLDEN=1 rewrites it; a missing file is a failure."""
    path = GOLDEN / f"{name}.json"
    text = json.dumps(data, indent=2, sort_keys=True) + "\n"
    if os.environ.get("UPDATE_GOLDEN") == "1":
        GOLDEN.mkdir(exist_ok=True)
        path.write_text(text)
        return
    assert path.exists(), f"golden {name} missing: run UPDATE_GOLDEN=1 pytest tests/test_golden.py, review, commit"
    assert path.read_text() == text, f"golden {name} differs"
