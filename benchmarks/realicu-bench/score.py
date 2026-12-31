"""The authors' numbers: each question is scored over the windows of a stay, and the stays are then averaged.

A task is one stay asked one question, so its own score already covers that stay's windows. This file averages those,
and pools every window to get the authors' own summary over the whole set, using their `evaluation` package, which it
imports from your clone.

The per-window rows come from each trial's `verifier/detail.json` in the run folder, which is where the grader wrote
them. Nothing about a patient passes through the run's own result file.
"""
import json
import sys
from collections import defaultdict

from medomni.core.protocol import Score, Scorer


class Authors(Scorer):
    def score(self, results):
        got = [(r, detail(r)) for r in results]
        graded = [(r, d) for r, d in got if d and d.get("rows")]
        parts = {"tasks": len(results), "stays": len({r.task.name.split("-", 1)[1] for r in results}),
                 "without_a_grade": sum(d is None or not d.get("rows") for _, d in got),
                 "windows_asked": sum(d["asked"] for _, d in graded),
                 "windows_readable": sum(d["readable"] for _, d in graded)}

        # Each question's own mean over every stay it was asked about. A stay the agent gave up on, or whose answer
        # the grader could not read, counts as a zero for that question: it was asked, so it counts.
        per_question = defaultdict(list)
        for r, d in got:
            value = r.rewards.get("reward") if r.finished and r.rewards else None
            per_question[r.task.about["template"]].append(float(value) if value is not None else 0.0)
        for q, these in sorted(per_question.items()):
            parts[f"{q}_mean"] = round(sum(these) / len(these), 4)
            parts[f"{q}_stays"] = len(these)

        pooled = defaultdict(list)
        for _, d in graded:
            for name, these in d["rows"].items():
                pooled[name] += these
        if pooled:
            parts.update(self.summary(pooled))

        means = [sum(v) / len(v) for v in per_question.values()]
        if not results:
            return Score(value=None, parts=parts, no_value="the run has no task, so there is nothing to average")
        return Score(value=round(100 * sum(means) / len(means), 2), parts=parts)

    def summary(self, pooled):
        """The authors' own summary over every window of the set, from their package in your clone."""
        clone = self.data / "realicu-bench"
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(clone)) if str(clone) not in sys.path else None
        # Their package is named `evaluation`, and Python keeps a module by its name alone. A build in the same
        # program has often imported it from its own copy of the data, which is gone by now, so it is dropped first.
        for name, module in list(sys.modules.items()):
            if name.split(".")[0] == "evaluation" \
                    and not str(getattr(module, "__file__", "") or "").startswith(str(clone)):
                del sys.modules[name]
        out = {}
        try:
            import pandas as pd
            from evaluation import active_risks, patient_status, recommendation
            for name, mod in (("patient_status", patient_status), ("active_risks", active_risks),
                              ("recommendation", recommendation)):
                if pooled.get(name):
                    # Their summary is a mapping of names to numbers; a part is one number, so it is flattened.
                    for k, v in mod.summarize(pd.DataFrame(pooled[name])).items():
                        if isinstance(v, (int, float)) and not isinstance(v, bool):
                            out[f"{name}_{k}"] = round(float(v), 4)
        except Exception as e:  # their package needs more than this machine has: say so rather than invent a number
            out["authors_summary_failed"] = 1
            print(f"the authors' summary was not computed: {type(e).__name__}: {e}", file=sys.stderr)
        return out


def detail(result):
    """What the grader wrote into /logs/verifier, kept by Harbor in the run folder."""
    p = result.folder / "verifier" / "detail.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None
