"""CliniCARE-Bench: one scenario asked of one patient is one atom task.

Each of the authors' 25 scenarios is a template, because each is a different question with its own rubrics and its
own label rules. The patient the question is asked about is the case. The agent reads the record through the authors'
own `mimic_tools` service, which serves one patient's Parquet tables and the public guideline corpus, and writes a
report with a verdict.

The authors' prompt, rubrics, label rules and task ids all come from their own code, so a run here can be compared
with theirs. Their task id ends in an unsalted hash of the patient and the scenario parameters, so it is treated as a
patient id: cases are numbered in the order of the cohort file, and their id never becomes a case or a container name.
Their id does reach the agent, inside their own prompt, which is their text and is not changed here.
"""
import csv
import datetime as dt
import json
import sys
import tomllib
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

from medomni.pipeline.construct.templates import Case, TemplateBuilder

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "schema.json").read_text())
TYPES = {"BIGINT": pa.int64(), "DOUBLE": pa.float64(), "VARCHAR": pa.string(), "BOOLEAN": pa.bool_(),
         "DATE": pa.date32(), "TIMESTAMP": pa.timestamp("us")}
LABELS = {"YES": "Yes", "NO": "No", "INDETERMINATE_LACK_OF_DATA": "Indeterminate – lack of data",
          "INDETERMINATE_MEDICAL_AMBIGUITY": "Indeterminate – medical ambiguity"}
#: The authors' own top-level modules. Python keeps a module by its name alone, so anything left from another copy of
#: their repository is dropped before importing, or a second build in the same program would read the first copy.
THEIRS = ("build_tasks", "clinicare_core")


def authors(clone: Path):
    """Their prompt, rubric and label-rule code, imported from your clone. No copy of it lives in this folder."""
    sys.dont_write_bytecode = True
    for path in (clone / "packages/clinicare_core/src", clone / "benchmark/scripts"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] in THEIRS and not str(getattr(module, "__file__", "") or "").startswith(str(clone)):
            del sys.modules[name]
    import build_tasks
    from clinicare_core import task_id
    build_tasks.task_id = task_id
    return build_tasks


class Scenarios(TemplateBuilder):
    name, version = "clinicare-bench", "1"

    def cases(self):
        clone = self.data / "clinicare-bench"
        up = authors(clone)
        made_up = self.set == "made-up"
        rows, patient_tables, corpus_dir = self.invented(clone) if made_up else self.real()
        folders = {tomllib.loads((d / "scenario.toml").read_text())["id"]: d
                   for d in sorted((clone / "benchmark/_scenarios").iterdir()) if (d / "scenario.toml").is_file()}
        gold_docs = up.load_policy_gold()
        corpus = {p.name: p.read_text() for p in sorted(corpus_dir.glob("*.md")) if p.name != "README.md"}
        if not made_up and (gone := {d for docs in gold_docs.values() for d in docs} - set(corpus)):
            raise ValueError(f"{len(gone)} governing guideline files are missing from the corpus")
        tail = ("\n\n" + (clone / "benchmark/_template/instruction_appendix.md").read_text()
                + "\n\n" + (clone / "benchmark/_template/instruction_policy.md").read_text()
                + (HERE / "instruction-no-mcp.md").read_text())
        tools = {f"environment/mimic_tools/{f.relative_to(clone / 'packages/mimic_tools/src/mimic_tools').as_posix()}": f
                 for f in sorted((clone / "packages/mimic_tools/src/mimic_tools").rglob("*"))
                 if f.is_file() and f.name != "build_local.py" and "__pycache__" not in f.parts}
        graders = {f"tests/{name}": clone / "benchmark/_template/tests" / name
                   for name in ("judge.py", "evidence.py", "policy_scoring.py")}

        for n, row in enumerate(rows, 1):
            folder = folders[row["scenario_id"]]
            sc = tomllib.loads((folder / "scenario.toml").read_text())
            theirs = up.task_id(sc["id"], sc["params"], row)
            if row.get("task_id", theirs) != theirs:
                raise ValueError(f"a task id in the cohort file does not match its parameters ({sc['id']})")
            case, label = f"{n:03d}", row["expected_label"]
            query = up.render_prompt(sc["prompt"], sc["params"], row, theirs)
            docs = gold_docs.get(sc["id"], [])
            bundle = {"task_id": theirs, "scenario_id": sc["id"], "prompt": query,
                      "clinical_question": sc.get("clinical_question", "").strip(),
                      "reference_spec": up.reference_spec_block(sc), "ground_truth_label": label,
                      "process_rubrics": up.load_rubrics(folder, sc["id"]), "policy_gold_docs": docs,
                      "policy_expected": bool(docs),
                      "policy_rubrics": up.load_rubrics(folder, sc["id"], "policy_rubrics.toml", "policy")}
            use = {"SUBJECT": row["subject_id"], "HADM": row.get("hadm_id", ""), "LABEL": LABELS[label],
                   "WRONG": LABELS["NO" if label == "YES" else "YES"],
                   "DOC": next((d for d in docs if d in corpus), min(corpus))}
            yield Case(sc["id"], case,
                       {"query": query + tail, "id": f"{sc['id']}-{case}", "about": sc["description"]},
                       shown={**tools,
                              **{f"environment/policy_corpus/{name}": body for name, body in corpus.items()},
                              **patient_tables(int(row["subject_id"]))},
                       hidden={**graders,
                               "tests/policy_corpus.json": json.dumps(corpus),
                               "tests/rubrics.json": json.dumps(bundle, indent=2),
                               **{f"solution/{name}": fill(HERE / "solution" / name, use)
                                  for name in ("solve.sh", "wrong.sh", "broken.sh")}},
                       # The expected verdict goes to the scorer here, and into no file the agent can read.
                       about={"scenario": sc["id"], "label": label})

    def real(self):
        """The authors' cohort over the Parquet tree their build_local.py makes."""
        tree, cohort = self.data / "clinicare-parquet", self.data / "clinicare-cohort"
        if gone := [t for t in SCHEMA if not (tree / f"{t}.parquet").is_file()]:
            raise ValueError(f"{len(gone)} of {len(SCHEMA)} tables are missing from the Parquet tree, such as {gone[:4]}")
        with open(cohort / "full750.csv", newline="") as f:
            rows = [{**{k: str(v) for k, v in json.loads(r["params_json"]).items()}, **r} for r in csv.DictReader(f)]

        def tables(subject):
            """Only this patient's rows, and the dictionary tables whole: the agent cannot read anyone else."""
            out = {}
            for t in SCHEMA:
                d = ds.dataset(tree / f"{t}.parquet")
                table = d.to_table(filter=ds.field("subject_id") == subject) if "subject_id" in d.schema.names \
                    else d.to_table()
                out[f"environment/mimic-data/{t}.parquet"] = parquet(table, self.cache, subject, t)
            return out
        return rows, tables, self.data / "clinicare-corpus"

    def invented(self, clone):
        """Four invented patients in the shape of the 41 tables. Their subject ids start with 9; real ones with 1."""
        day = lambda n, h=8: dt.datetime(2150, 1, 1, h) + dt.timedelta(days=n)  # noqa: E731
        data = {}

        def patient(s, stays, creatinine=(), icd="Z0000", died=False, ct=None):
            rows = data[s] = {t: [] for t in SCHEMA}
            rows["hosp/patients"] = [dict(subject_id=s, gender="F", anchor_age=60, anchor_year=2150,
                                          anchor_year_group="2014 - 2016")]
            for n, (b0, b1) in enumerate(stays):
                h = s - 70000000 + n  # an 8-digit hadm_id that starts with 2, as the real ones do
                rows["hosp/admissions"].append(dict(subject_id=s, hadm_id=h, admittime=day(b0), dischtime=day(b1),
                                                    admission_type="EW EMER.",
                                                    discharge_location="DIED" if died else "HOME",
                                                    hospital_expire_flag=int(died)))
                rows["icu/icustays"].append(dict(subject_id=s, hadm_id=h, stay_id=h + 10000000,
                                                 first_careunit="Invented ICU", last_careunit="Invented ICU",
                                                 intime=day(b0, 10), outtime=day(b1, 6), los=float(b1 - b0)))
                rows["hosp/diagnoses_icd"].append(dict(subject_id=s, hadm_id=h, seq_num=1, icd_code=icd, icd_version=10))
            h = s - 70000000
            rows["hosp/poe"] = [dict(poe_id=f"{s}-1", poe_seq=1, subject_id=s, hadm_id=h,
                                     ordertime=day(ct if ct is not None else 1), order_type="Radiology",
                                     order_subtype="CT Scan", transaction_type="New", order_status="Inactive")]
            rows["hosp/labevents"] = [dict(labevent_id=s * 10 + i, subject_id=s, hadm_id=h, itemid=50912,
                                           charttime=day(d), storetime=day(d, 9), value=str(v), valuenum=v,
                                           valueuom="mg/dL")
                                      for i, (d, v) in enumerate(creatinine)]
        patient(90000001, [(0, 5), (17, 20)])
        patient(90000002, [(0, 6)], creatinine=[(0, 0.9), (1, 0.9), (3, 0.9), (4, 0.8)], ct=2)
        patient(90000003, [(0, 5)], died=True)
        patient(90000004, [(0, 6)], creatinine=[(0, 6.1), (1, 5.8), (3, 6.6)], icd="N186", ct=2)
        common = {"hosp/d_labitems": [dict(itemid=50912, label="Creatinine", fluid="Blood", category="Chemistry")],
                  "hosp/d_icd_diagnoses": [dict(icd_code="N186", icd_version=10, long_title="End stage renal disease")],
                  "hosp/d_icd_procedures": [dict(icd_code="0000000", icd_version=10, long_title="Invented procedure")]}
        cohort = [("readmission-30d", 90000001, "YES"), ("post-ct-aki", 90000002, "NO"),
                  ("readmission-30d", 90000003, "INDETERMINATE_LACK_OF_DATA"),
                  ("post-ct-aki", 90000004, "INDETERMINATE_MEDICAL_AMBIGUITY")]
        rows = [dict(scenario_id=c, subject_id=str(s), hadm_id=str(s - 70000000), expected_label=x)
                for c, s, x in cohort]

        def tables(subject):
            out = {}
            for t, cols in SCHEMA.items():
                schema = pa.schema([(c, TYPES[k]) for c, k in cols])
                table = pa.Table.from_pylist(common.get(t) or data[subject][t], schema=schema)
                out[f"environment/mimic-data/{t}.parquet"] = parquet(table, self.cache, subject, t)
            return out
        return rows, tables, clone / "benchmark/corpus_public"


def parquet(table, cache, subject, name):
    """One patient's table as a file. Parquet is bytes, not text, so it is written in the cache and copied from there."""
    path = cache / "tables" / str(subject) / f"{name}.parquet"
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table.replace_schema_metadata(None), path, compression="zstd")
    return path


def fill(path, use):
    text = path.read_text()
    for k, v in use.items():
        text = text.replace(f"@{k}@", str(v))
    return text
