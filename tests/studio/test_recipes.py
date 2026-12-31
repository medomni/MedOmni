"""Recipes (part 6): the ported Stage 1 prototype recipes validate; references across files are checked. The v1 builder's (R-147)."""
import shutil
from pathlib import Path

import pytest
import yaml

from medomni.pipeline import contracts as c
from medomni.pipeline import families
from medomni.pipeline.construct.build import contracts as v1
from medomni.pipeline.construct.build.recipes import check_cohort, check_package
from medomni.pipeline.construct.testing import DATASETS

FIXTURES = Path(__file__).parents[1] / "pipeline" / "fixtures" / "recipes"  # where the v0.2 template converter reads them
REPO = Path(__file__).resolve().parents[2]


def test_s1_recipes_validate():
    fams = set(families.load_registry(REPO))
    n_cohorts = n_labels = 0
    for d in sorted(FIXTURES.iterdir()):
        labels = c.load(d / "labels.yaml", v1.LabelLibrary)
        n_labels += len(labels.root)
        for name, entry in yaml.safe_load((d / "cohorts.yaml").read_text()).items():
            cohort = c.load_data({"version": "1.0"} | entry["cohort"], v1.Cohort, name)  # the prototype recipes predate versions (R-106)
            assert check_cohort(name, cohort, dataset=d.name, targets=entry["targets"], labels=labels,
                                definitions=None, codes=None, families=fams) == [], name
            n_cohorts += 1
        if (d / "evidence.yaml").exists():
            c.load(d / "evidence.yaml", v1.EvidenceRules)
    assert (n_cohorts, n_labels) == (35, 49)


def test_s1_forms_the_contracts_gained():
    mimic = c.load(FIXTURES / "mimic/labels.yaml", v1.LabelLibrary).root
    assert mimic["outcome:readmit-30d"].other_visit and mimic["outcome:in-hospital-death"].same_visit
    assert mimic["outcome:los-gt7"].none == "MIMIC//DISCHARGE"
    bdsp = yaml.safe_load((FIXTURES / "bdsp/cohorts.yaml").read_text())
    conv = [q for e in bdsp.values() for q in e["cohort"].get("require", []) if "converts" in q]
    assert len(conv) == 6
    ev = c.load(FIXTURES / "mimic/evidence.yaml", v1.EvidenceRules)
    assert ev.tables["labevents"].drop == "guard" and ev.tables["admissions"].blank_in_index_visit == "guard.fields"


@pytest.mark.parametrize("shape", ["dummy-mimic", "dummy-omop", "dummy-bdsp"])
def test_dummy_packages_cross_check(shape):
    assert check_package(DATASETS / shape) == []


def _pkg(tmp_path):
    pkg = tmp_path / "dummy-mimic"
    shutil.copytree(DATASETS / "dummy-mimic", pkg)
    return pkg


def _edit(path, fn):
    data = yaml.safe_load(path.read_text())
    fn(data)
    path.write_text(yaml.safe_dump(data, sort_keys=False))


TEMPLATE = "tasks/dummy-mimic_aki/template.yaml"
COHORT = "tasks/dummy-mimic_aki/cohorts/n4.yaml"


@pytest.mark.parametrize("file, edit, match", [
    (TEMPLATE, lambda d: d["targets"][0].update(label="dummy-mimic:sepsis"), "label 'sepsis'"),
    (TEMPLATE, lambda d: d["targets"][0].update(label="other-ds:aki"), "names a label of other-ds"),
    ("labels.yaml", lambda d: d["aki"]["guard"].update(codes=["^NOPE//"]), "guard: code '\\^NOPE//'"),
    ("labels.yaml", lambda d: d["aki"].update(exists="^SEPSIS//"), "label aki: code"),
    (COHORT, lambda d: d["require"].append({"has_label": "sepsis"}), "has_label names 'sepsis'"),
    (COHORT, lambda d: d["select"].update(by=["sepsis"]), "select.by names 'sepsis'"),
    (COHORT, lambda d: d["require"].append({"definition": "adult"}), "definition 'adult'"),
    (COHORT, lambda d: d["require"].append({"files": ["no-such-family"]}), "unknown family"),
    (COHORT, lambda d: d["require"].append({"any": ["^NOPE//"]}), "matches nothing"),
    ("evidence.yaml", lambda d: d["tables"].update(no_table={"time": "t"}), "table 'no_table'"),
])
def test_references_are_checked(tmp_path, file, edit, match):
    pkg = _pkg(tmp_path)
    _edit(pkg / file, edit)
    problems = check_package(pkg)
    assert any(__import__("re").search(match, p) for p in problems), problems


def test_shared_codes_need_no_listing():
    assert check_cohort("x", c.load_data({"version": "1.0", "source": "all", "anchor": {"event": "ICU_ADMISSION"},
                                           "require": [{"any": ["^DIAGNOSIS//ICD//(N17|584)"]}],
                                           "select": {"n": 4, "seed": 7}}, v1.Cohort),
                        dataset="d", targets={}, labels=c.load_data({"x": {"exists": "A", "from": "any", "to": "any"}},
                                                                     v1.LabelLibrary),
                        definitions=None, codes={"A"}, families=set()) == []


@pytest.mark.parametrize("draw, ok", [({"n": 4, "seed": 7}, True), ({"n": 4, "seed": "2026|ladder", "by": ["a"]}, True),
                                      ({"n": 0, "seed": 7}, False), ({"n": 4}, False), ({"seed": 7}, False)])
def test_draw(draw, ok):
    data = {"version": "1.0", "source": "all", "anchor": {"event": "ADMISSION"}, "select": draw}
    if ok:
        c.load_data(data, v1.Cohort)
    else:
        with pytest.raises(c.ContractError):
            c.load_data(data, v1.Cohort)


def test_label_rules():
    c.load_data({"x": {"none": "A", "from": "anchor", "to": "anchor + 1 days", "same_visit": True}}, v1.LabelLibrary)
    with pytest.raises(c.ContractError, match="exclude each other"):
        c.load_data({"x": {"exists": "A", "from": "any", "to": "any", "same_visit": True, "other_visit": True}},
                    v1.LabelLibrary)
    with pytest.raises(c.ContractError, match="exactly one"):
        c.load_data({"x": {"exists": "A", "none": "B", "from": "any", "to": "any"}}, v1.LabelLibrary)
    c.load_data({"version": "1.0", "source": "all", "anchor": {"event": "A"}, "require": [{"converts": {"min_families": 3}}],
                 "select": {"n": 4, "seed": 7}}, v1.Cohort)
