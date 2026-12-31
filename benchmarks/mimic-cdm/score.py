"""The authors' set scores (evaluate_cdm.py and their benchmark notebook): a mean per disease, then the mean of the
four diseases, so that a disease with more patients does not weigh more.

The headline is Gracious Diagnosis: the diagnosis counted right if it names the condition, in the authors' own words
or in any of the forms their evaluator accepts. Their other numbers come with it as parts.

Which disease a case is comes from the task's `about`, which no file of the task holds. A patient who ran out of time, or whose answer the
grader could not read, has no diagnosis, which is a zero and not a missing value: they still count in the mean.
"""
from medomni.core.protocol import Score, Scorer

DISEASES = ["appendicitis", "cholecystitis", "diverticulitis", "pancreatitis"]
# The authors' per-patient numbers, as the grader names them in reward.json.
PLAIN = ["diagnosis", "gracious_diagnosis", "physical_examination", "late_physical_examination", "action_parsing",
         "treatment_parsing", "diagnosis_parsing", "rounds", "invalid_tools", "unnecessary_laboratory_tests",
         "unnecessary_imaging", "imaging"]


class GraciousDiagnosis(Scorer):
    def score(self, results):
        # Every patient who was asked counts. One who ran out of time, or whose answer the grader could not read, has
        # no row of numbers, so each of them is a zero for that patient: the mean is over the patients asked, not over
        # the ones who answered. `ungraded` says how many those were.
        asked = {d: [r for r in results if r.task.about["pathology"] == d] for d in DISEASES}
        got = {d: [r.rewards for r in asked[d] if r.finished and r.rewards] for d in DISEASES}
        here = [d for d in DISEASES if asked[d]]

        def over(get):
            """A mean per disease over the patients asked, then the mean of those."""
            per = {d: sum(get(w) for w in got[d]) / len(asked[d]) for d in here}
            return {"mean": round(sum(per.values()) / len(per), 4), **{d: round(v, 4) for d, v in per.items()}}

        # `diseases` under four means this is not the published measure, which averages all four.
        parts = {"patients": len(results), "ungraded": sum(not (r.finished and r.rewards) for r in results),
                 "diseases": len(here), "over_limit": sum(w["over_limit"] for d in here for w in got[d])}
        for f in PLAIN:
            if here and all(f in w for d in here for w in got[d]):
                parts[f] = over(lambda w, f=f: w[f])["mean"]
        if not here:
            return Score(value=None, parts=parts, no_value="the run has no patient, so there is nothing to average")
        # Their Laboratory Tests count is out of however many categories that disease requires. A patient with none
        # required has asked for all of them, as with the treatment below: a share out of nothing is not a zero.
        parts["laboratory_tests_share"] = over(
            lambda w: w["laboratory_tests"] / w["lab_categories"] if w["lab_categories"] else 1.0)["mean"]
        parts["treatment_requested_when_required"] = over(
            lambda w: w["treatment_requested"] / w["treatment_required"] if w["treatment_required"] else 1.0)["mean"]
        for d, v in over(lambda w: w["gracious_diagnosis"]).items():
            if d != "mean":
                parts[f"gracious_diagnosis_{d}"] = v
        return Score(value=round(100 * over(lambda w: w["gracious_diagnosis"])["mean"], 2), parts=parts)
