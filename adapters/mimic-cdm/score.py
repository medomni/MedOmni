"""The authors' set scores (evaluate_cdm.py and their benchmark notebook): a mean per disease, then the mean of the
four diseases, so that a disease with more patients does not weigh more.

The headline is Gracious Diagnosis: the diagnosis counted right if it names the condition, in the authors' own words
or in any of the forms their evaluator accepts. Their other numbers come with it as parts.

Which disease a case is comes from `diseases.json`, written by `cases.py` into the set's `score/` folder, beside this
file and mounted by no task. A patient who ran out of time has no diagnosis, which is a zero and not a missing value.
"""
import argparse
import json
from pathlib import Path

DISEASES = ["appendicitis", "cholecystitis", "diverticulitis", "pancreatitis"]
# The authors' per-patient numbers, as the grader names them in reward.json.
PLAIN = ["diagnosis", "gracious_diagnosis", "physical_examination", "late_physical_examination", "action_parsing",
         "treatment_parsing", "diagnosis_parsing", "rounds", "invalid_tools", "unnecessary_laboratory_tests",
         "unnecessary_imaging", "imaging"]

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]
diseases = json.loads((Path(__file__).parent / "diseases.json").read_text())

# A task with no rewards never reached the grader. The authors' own runs have no row for it either, so it is counted
# in `patients` and left out of the means, and `ungraded` says how many.
got = {d: [r["rewards"] for r in rows if diseases[r["case"]] == d and r["rewards"]] for d in DISEASES}
here = [d for d in DISEASES if got[d]]


def over(get):
    """A mean per disease, then the mean of those."""
    per = {d: sum(get(w) for w in got[d]) / len(got[d]) for d in here}
    return {"mean": round(sum(per.values()) / len(per), 4), **{d: round(v, 4) for d, v in per.items()}}


# `diseases` under four means this is not the published measure, which averages all four.
parts = {"patients": len(rows), "ungraded": sum(not r["rewards"] for r in rows),
         "diseases": len(here), "over_limit": sum(w["over_limit"] for d in here for w in got[d])}
for f in PLAIN:
    if here and all(f in w for d in here for w in got[d]):
        parts[f] = over(lambda w: w[f])["mean"]
if here:
    # Their Laboratory Tests count is out of however many categories that disease requires.
    parts["laboratory_tests_share"] = over(lambda w: w["laboratory_tests"] / w["lab_categories"])["mean"]
    parts["treatment_requested_when_required"] = over(
        lambda w: w["treatment_requested"] / w["treatment_required"] if w["treatment_required"] else 1.0)["mean"]
    for d, v in over(lambda w: w["gracious_diagnosis"]).items():
        if d != "mean":
            parts[f"gracious_diagnosis_{d}"] = v

if not here:
    a.out.write_text(json.dumps({"value": None, "parts": parts,
                                 "undefined": "no patient reached the authors' evaluator, so there is nothing to average"}))
else:
    value = round(100 * over(lambda w: w["gracious_diagnosis"])["mean"], 2)
    a.out.write_text(json.dumps({"value": value, "parts": parts}))
