"""The authors' verdict score: accuracy over the set, with macro-F1 over the four classes beside it.

The verdict is the only part of their score that needs no model. They also report process and policy scores, judged
by a model after the run; those are not computed here, and the README says so.

Each task's verdict arrives as a number, because a reward is a number. The expected verdict comes from the task's
`about`, which no file of the task holds.
"""
from medomni.core.protocol import Score, Scorer

LABELS = ["YES", "NO", "INDETERMINATE_LACK_OF_DATA", "INDETERMINATE_MEDICAL_AMBIGUITY"]


class Verdict(Scorer):
    def score(self, results):
        # A task with no rewards never reached the authors' grader. It has no verdict, which is a wrong answer and
        # not a missing one: their own runs count a missing report as wrong.
        got = [(r.task.about["label"], int(r.rewards["verdict"]) if r.rewards else -1, r.rewards or {})
               for r in results]

        def f1(label):
            i = LABELS.index(label)
            tp = sum(want == label and is_ == i for want, is_, _ in got)
            said = sum(is_ == i for _, is_, _ in got)
            due = sum(want == label for want, _, _ in got)
            if not due:
                return None
            p = tp / said if said else 0.0
            r = tp / due
            return 2 * p * r / (p + r) if p + r else 0.0

        here = [x for x in (f1(c) for c in LABELS) if x is not None]
        right = sum(want == (LABELS[is_] if 0 <= is_ < len(LABELS) else None) for want, is_, _ in got)
        parts = {"questions": len(got), "scenarios": len({r.task.about["scenario"] for r in results}),
                 "classes_asked_for": len(here),
                 "no_verdict": sum(is_ < 0 for _, is_, _ in got),
                 "no_report": sum(not w.get("report_present", 0) for _, _, w in got)}
        if here:
            parts["macro_f1"] = round(sum(here) / len(here), 4)
        for k in ("grounding_id_precision", "policy_f1"):
            these = [w[k] for _, _, w in got if k in w]
            if these:
                parts[k] = round(sum(these) / len(these), 4)
        for c in LABELS:
            x = f1(c)
            if x is not None:
                parts[f"f1_{c.lower()}"] = round(x, 4)
        if not got:
            return Score(value=None, parts=parts, no_value="the run has no task")
        return Score(value=round(100 * right / len(got), 2), parts=parts)
