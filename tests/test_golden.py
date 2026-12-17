"""BOM and cut plans of the seed designs equal the golden files in tests/golden/.

To create or refresh them: UPDATE_GOLDEN=1 pytest tests/test_golden.py, review the diff, commit tests/golden/."""
import pytest

from furniture_core import build_bom, build_cut_plans, resolve

from conftest import SEEDS, assert_golden, load_seed


@pytest.mark.parametrize("slug", SEEDS)
def test_bom_golden(catalog, slug):
    design = resolve(load_seed(slug))
    assert_golden(f"{slug}.bom", build_bom(design, build_cut_plans(design, catalog), catalog))


@pytest.mark.parametrize("slug", SEEDS)
def test_cuts_golden(catalog, slug):
    design = resolve(load_seed(slug))
    assert_golden(f"{slug}.cuts", build_cut_plans(design, catalog))
