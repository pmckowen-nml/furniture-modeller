import json

import pytest

from furniture_core.cli import main

from conftest import ROOT


def run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.mark.parametrize("slug", ["bookcase", "lounge-chair", "steel-bench"])
def test_check_json(capsys, slug):
    code, out, _ = run(capsys, "check", slug, "--json")
    data = json.loads(out)
    assert code == 0 and data["ok"] is True and data["failed"] == [] and data["design"] == slug


def test_check_fails_with_exit_1_on_a_bad_design(capsys, tmp_path):
    bad = (ROOT / "designs" / "bookcase.yaml").read_text().replace("overall: {w: width,", "overall: {w: width + 10,")
    path = tmp_path / "bad.yaml"
    path.write_text(bad)
    code, out, _ = run(capsys, "check", str(path), "--json")
    data = json.loads(out)
    assert code == 1 and data["ok"] is False and data["failed"] == ["closure"]


def test_bom_json(capsys):
    code, out, _ = run(capsys, "bom", "bookcase", "--json")
    data = json.loads(out)
    assert code == 0 and data["lines"] and data["total_cost"] > 0
    assert {"sku", "to_buy", "waste", "cost"} <= set(data["lines"][0])


def test_cuts_json(capsys):
    code, out, _ = run(capsys, "cuts", "steel-bench", "--json")
    data = json.loads(out)
    assert code == 0 and data["unplaced"] == [] and {p["kind"] for p in data["plans"]} == {"1d"}


def test_steps_json(capsys):
    code, out, _ = run(capsys, "steps", "lounge-chair", "--json")
    data = json.loads(out)
    assert code == 0 and data[0]["kind"] == "cut" and data[-1]["id"] == "install-padding"


def test_export_json(capsys):
    code, out, _ = run(capsys, "export", "steel-bench", "--json")
    data = json.loads(out)
    assert code == 0 and data["slug"] == "steel-bench" and data["parts"] and data["steps"]
    assert data["welds"] and all(w["weld_length_mm"] > 0 for w in data["welds"])


def test_export_to_file(capsys, tmp_path):
    target = tmp_path / "out.json"
    code, out, _ = run(capsys, "export", "bookcase", "-o", str(target))
    assert code == 0 and out == "" and json.loads(target.read_text())["slug"] == "bookcase"


@pytest.mark.parametrize("cmd", ["check", "bom", "cuts", "steps", "export"])
def test_text_output(capsys, cmd):
    code, out, _ = run(capsys, cmd, "bookcase")
    assert code == 0 and out.strip()


@pytest.mark.parametrize("cmd", ["check", "bom", "cuts", "steps", "export"])
def test_unknown_design_exits_2(capsys, cmd):
    code, _, err = run(capsys, cmd, "no-such-design", "--json")
    assert code == 2 and "no-such-design" in err
