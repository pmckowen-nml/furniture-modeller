import copy

import pytest

from furniture_core import (build_bom, build_cut_plans, build_steps, failed_checks, lint_catalog, resolve,
                            run_checks)
from furniture_core.catalog import Catalog, load_catalog

import mutants
from conftest import ROOT, SEEDS, load_seed


def test_catalog_lints_clean(catalog):
    assert lint_catalog(catalog) == []


@pytest.mark.parametrize(
    "edit,fragment",
    [
        (lambda items, i: items.append(dict(items[i])), "duplicate sku"),
        (lambda items, i: items[i].update(price=-1), "price"),
        (lambda items, i: items[i].pop("length"), "missing length"),
        (lambda items, i: items[i].update(section=[19.05, 100.0]), "not the actual size"),
        (lambda items, i: items[i].update({"class": "unobtainium"}), "unknown class"),
    ],
)
def test_catalog_lint_catches(catalog, edit, fragment):
    items = copy.deepcopy(catalog.stock_list)
    edit(items, next(n for n, item in enumerate(items) if item["class"] == "lumber"))
    errors = lint_catalog(Catalog(catalog.classes, items))
    assert any(fragment in e for e in errors), errors


@pytest.mark.parametrize("slug", SEEDS)
def test_seed_passes_every_check(catalog, slug):
    issues = run_checks(load_seed(slug), catalog)
    assert [i.message for i in issues if i.severity == "error"] == []


def _run_mutant(catalog, name):
    mutator, expected = mutants.MUTANTS[name]
    doc = load_seed("bookcase")
    design = resolve(doc)
    plans = build_cut_plans(design, catalog)
    base = {"plans": plans, "bom": build_bom(design, plans, catalog), "steps": build_steps(design, catalog)}
    overrides = mutator(doc, base)
    return expected, run_checks(doc, catalog, **overrides)


@pytest.mark.parametrize("name", sorted(mutants.MUTANTS))
def test_mutant_is_flagged_by_its_own_check_only(catalog, name):
    expected, issues = _run_mutant(catalog, name)
    assert failed_checks(issues) == {expected}, [(i.check, i.message) for i in issues]


def test_every_check_has_a_mutant():
    from furniture_core import CHECKS

    assert {expected for _, expected in mutants.MUTANTS.values()} == set(CHECKS)


def test_dado_declared_overlap_is_allowed_but_undeclared_is_not(catalog):
    doc = load_seed("bookcase")
    doc["joints"] = [j for j in doc["joints"] if j["type"] != "dado"]  # top, bottom, shelves now penetrate the sides
    issues = run_checks(doc, catalog)
    assert "overlap" in failed_checks(issues)
