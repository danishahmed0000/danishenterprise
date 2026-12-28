import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_catalogue
import check_drift
import new_skill
import publish
import validate
from common import FOLDERS, ROOT


@pytest.fixture
def repo(tmp_path):
    for name in [*FOLDERS, "schemas", "templates", "use-cases"]:
        shutil.copytree(ROOT / name, tmp_path / name)
    return tmp_path


def edit(path, old, new):
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_repository_is_valid(repo):
    assert validate.main([], repo) == 0


@pytest.mark.parametrize("file, old, new", [
    ("action/contact-carrier/policy.yaml", "on_timeout: cancel", "on_timeout: approve"),
    ("action/contact-carrier/policy.yaml", "autonomy: ask", "autonomy: always"),
    ("action/contact-carrier/policy.yaml", "version: 0.1.0", "version: 0.2.0"),
    ("action/contact-carrier/SKILL.md", "name: contact-carrier", "name: contact"),
    ("action/contact-carrier/SKILL.md", "remind-carrier, ", "no-such-skill, "),
    ("action/contact-carrier/evals/evals.json", "must_ask", "must_act"),
    ("semantic/cad-carrier-adherence/bindings/databricks-app.yaml", "platform: databricks-app", "platform: copilot-studio"),
    ("use-cases/cad.yaml", "send_enabled: false", "send_enabled: true"),
    ("knowledge/carrier-contact-rules/SKILL.md", "# Carrier contact rules", "password: hunter2hunter2"),
])
def test_broken_rule_is_caught(repo, file, old, new):
    edit(repo / file, old, new)
    assert validate.main([], repo) == 1


def test_every_yaml_file_loads():
    files = [f for f in ROOT.rglob("*.y*ml") if "dist" not in f.parts]
    assert len(files) > 15
    for f in files:
        assert yaml.safe_load(f.read_text(encoding="utf-8")) is not None, f


def test_missing_file_is_caught(repo):
    (repo / "semantic/cad-carrier-adherence/traps.md").unlink()
    assert validate.main([], repo) == 1


def test_release_blocked_until_values_set_and_evals_pass(repo):
    name, d = "contact-carrier", repo / "action/contact-carrier"
    assert validate.main(["--release", name], repo) == 1
    for f in d.rglob("*"):
        if f.is_file():
            f.write_text(f.read_text(encoding="utf-8")
                         .replace("stand_in: TO_SET", "stand_in: deputy").replace("TO_SET", "1"), encoding="utf-8")
    assert validate.main(["--release", name], repo) == 1
    cases = json.loads((d / "evals/evals.json").read_text())["cases"]
    run = {"version": "0.1.0", "cases": [{"id": c["id"], "passed": True} for c in cases]}
    (d / "evals/last-run.json").write_text(json.dumps(run))
    assert validate.main(["--release", name], repo) == 0
    run["cases"][0]["passed"] = False
    (d / "evals/last-run.json").write_text(json.dumps(run))
    assert validate.main(["--release", name], repo) == 1


@pytest.mark.parametrize("kind", list(FOLDERS))
def test_new_skill_from_template_is_valid(repo, kind):
    new_skill.create(kind, "sample-skill", repo)
    assert validate.main([], repo) == 0
    with pytest.raises(ValueError):
        new_skill.create(kind, "contact-carrier", repo)


def test_actions_go_only_to_the_app(repo):
    assert "contact-carrier" in publish.package("databricks-app", repo)["skills"]
    for platform in ("copilot-studio",):
        assert "contact-carrier" not in publish.package(platform, repo)["skills"]


def test_drift_is_found(repo):
    publish.package("databricks-app", repo)
    out = repo / "dist/databricks-app"
    assert check_drift.compare(out / "manifest.json", out) == []
    edit(out / "contact-carrier/policy.yaml", "autonomy: ask", "autonomy: act")
    assert check_drift.compare(out / "manifest.json", out) == ["contact-carrier: changed on the platform"]


def test_catalogue_check(repo):
    assert build_catalogue.main(["--check"], repo) == 1
    assert build_catalogue.main([], repo) == 0
    assert build_catalogue.main(["--check"], repo) == 0
