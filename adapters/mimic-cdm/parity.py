"""The authors' side of MIMIC-CDM: the patient history they give an agent, and the reference their evaluators grade on.

Both are read from the connected dataset, not from this adapter. Cases are ordered by a hash of the stay, so the
order is worked out again here to find which patient a case is about.
"""
import hashlib
import json

import pandas as pd

from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

HISTORY = "## Patient history\n\n"
INVENTED = ("the patients of this set are invented, so there is no history or reference of the authors' to compare; "
            "the full set compares both, from MIMIC-IV-Ext-CDM under its data use agreement")


class MimicCDM(ParityRules):
    authors = "the authors' own dataset files, at the version in adapter.toml"

    def __init__(self, *args):
        super().__init__(*args)
        self.made_up = self.built.root.name == "made-up"
        if self.made_up:
            return
        folder = self.data / "mimic-iv-ext-cdm"
        groups = json.loads((folder / "pathology_ids.json").read_text())
        order = sorted(((int(i), p) for p, ids in groups.items() for i in ids),
                       key=lambda c: hashlib.sha256(str(c[0]).encode()).hexdigest())
        self.stay = {f"clinic-cdm-{n:04d}": hadm for n, (hadm, _) in enumerate(order, 1)}
        read = lambda f, **k: pd.read_csv(folder / f, **k)  # noqa: E731
        self.history = {int(r["hadm_id"]): r["hpi"] for r in
                        read("history_of_present_illness.csv", keep_default_na=False).to_dict("records")}
        self.reference = {}
        for name, column, key in (("discharge_diagnosis", "discharge_diagnosis", "diagnosis"),
                                  ("icd_diagnosis", "icd_diagnosis", "icd"),
                                  ("discharge_procedures", "discharge_procedure", "procedures")):
            for r in read(f"{name}.csv", keep_default_na=False).to_dict("records"):
                self.reference.setdefault(int(r["hadm_id"]), {}).setdefault(key, []).append(r[column])

    def mine(self):
        return {t: self.stay[t] for t in self.tasks if t in self.stay}

    def authors_questions(self):
        if self.made_up:
            raise NotPossible(INVENTED)
        return {t: self.history[hadm].strip() for t, hadm in self.mine().items()}

    def our_question(self, task):
        """Only the history: the rest of our instruction says how to ask the clinic, which the README lists."""
        text = (self.tasks[task] / "instruction.md").read_text(encoding="utf-8")
        return text.partition(HISTORY)[2]

    def authors_key(self):
        """What their evaluators grade a diagnosis against: the discharge diagnosis, the coded ones, the procedures."""
        if self.made_up:
            raise NotPossible(INVENTED)
        found = {}
        for task, hadm in self.mine().items():
            r = self.reference.get(hadm, {})
            found[task] = [r.get("diagnosis", [""])[0], r.get("icd", []), r.get("procedures", [])]
        return found

    def our_key(self, task):
        theirs = json.loads((self.tasks[task] / "tests/truth.json").read_text())["reference"]
        return [theirs[0], theirs[1], theirs[4]]  # the ICD procedure codes are compared by their own columns

    def authors_answers(self):
        raise NotPossible("their four evaluators are the code the task's own grader runs, and the answers of their "
                          "published runs are not in the repository")

    def authors_benchmark_scores(self):
        raise NotPossible("the paper's numbers are over all 2,400 patients, and the answers behind them are not "
                          "published")


if __name__ == "__main__":
    MimicCDM.main()
