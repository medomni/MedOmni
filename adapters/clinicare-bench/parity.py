"""The authors' side of CliniCARE-Bench: the prompt their own code renders, and their cohort's expected verdicts.

On `made-up` the patients and their verdicts are invented here, so only the prompt can be compared.
"""
import csv
import json
import sys

from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

INVENTED = ("the four patients of this set and their expected verdicts are invented here; the authors' key is the "
            "expected_label column of their full750 cohort, which needs a PhysioNet credential")


class CliniCAREBench(ParityRules):
    authors = "the authors' own prompt renderer and cohort file, at the commit in adapter.toml"

    def __init__(self, *args):
        super().__init__(*args)
        self.made_up = self.built.root.name == "made-up"
        up = self.data / "clinicare-bench"
        sys.dont_write_bytecode = True
        sys.path[:0] = [str(up / "packages/clinicare_core/src"), str(up / "benchmark/scripts")]
        import build_tasks
        import tomllib
        from clinicare_core import task_id

        self.them, self.task_id, self.up = build_tasks, task_id, up
        self.scenario = {}
        for d in sorted((up / "benchmark/_scenarios").iterdir()):
            if (d / "scenario.toml").is_file():
                sc = tomllib.loads((d / "scenario.toml").read_text())
                self.scenario[sc["id"]] = sc
        self.row = {c.task: self.cohort_row(c) for c in self.cases}

    def cohort_row(self, case):
        """The cohort line behind a case: the authors' own file, or the one invented here, in their column shape."""
        number = int(case.case)
        if not self.made_up:
            with open(self.data / "clinicare-cohort/full750.csv", newline="") as f:
                rows = list(csv.DictReader(f))
            r = rows[number - 1]
            return {**{k: str(v) for k, v in json.loads(r["params_json"]).items()}, **r}
        truth = json.loads((self.built.score / "truth.json").read_text())[case.case]
        ids = json.loads((self.built.score / "upstream-ids.json").read_text())
        return {"scenario_id": truth["scenario"], "expected_label": truth["label"], "task_id": ids[case.case],
                "subject_id": "", "hadm_id": ""}

    def authors_questions(self):
        """Their render_prompt, run again from their repository for each case."""
        found = {}
        for task, row in self.row.items():
            sc = self.scenario[row["scenario_id"]]
            if self.made_up:  # their renderer needs the patient their cohort names, which here is invented
                row = dict(row, **self.patient_of(task))
            found[task] = self.them.render_prompt(sc["prompt"], sc["params"], row, row["task_id"])
        return found

    def patient_of(self, task):
        """Which invented patient and stay a case is about, read from the rows mounted into its own tool server."""
        import pyarrow.parquet as pq

        folder = self.tasks[task] / "environment/mimic-data/hosp"
        [who] = pq.read_table(folder / "patients.parquet").to_pylist()
        stays = pq.read_table(folder / "admissions.parquet").to_pylist()
        return {"subject_id": str(who["subject_id"]), "hadm_id": str(stays[0]["hadm_id"]) if stays else ""}

    def explain(self, task, ours, theirs):
        if ours.startswith(theirs.rstrip()):
            return ("ours adds, below their prompt, their own appendix and policy notes and how to call the tool "
                    "server from a shell instead of through MCP")
        return ""

    def authors_key(self):
        if self.made_up:
            raise NotPossible(INVENTED)
        return {t: row["expected_label"] for t, row in self.row.items()}

    def our_key(self, task):
        case = next(c.case for c in self.cases if c.task == task)
        return json.loads((self.built.score / "truth.json").read_text())[case]["label"]

    def authors_answers(self):
        raise NotPossible("their verdict grader is the code the task's own grader runs, and they publish no reports of "
                          "their own runs to score beside it")

    def authors_benchmark_scores(self):
        raise NotPossible("the repository links no paper and publishes no run of its own")


if __name__ == "__main__":
    CliniCAREBench.main()
