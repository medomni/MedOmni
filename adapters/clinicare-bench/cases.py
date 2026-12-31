"""CliniCARE-Bench: one scenario asked of one patient is one atom task.

Each of the authors' 25 scenarios is a template, because each is a different question with its own rubrics and its
own label rules. The patient the question is asked about is the case. The agent reads the record through the authors'
own `mimic_tools` service, which serves one patient's Parquet tables and the public guideline corpus, and writes a
report with a verdict.

The authors' prompt, rubrics, label rules and task ids all come from their own code, so a run here can be compared
with theirs. Their task id ends in an unsalted hash of the patient and the scenario parameters, so it is treated as a
patient id: cases are numbered in the order of the cohort file, and the map from a case to their id is written into
the set's `score/` folder, which stays on this machine. Their id does reach the agent, inside their own prompt, which
is their text and is not changed here.
"""
import argparse
import csv
import datetime as dt
import json
import shutil
import sys
import tomllib
from pathlib import Path

import pyarrow as pa
import pyarrow.dataset as ds
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()

UP = a.data / "clinicare-bench"
sys.path[:0] = [str(UP / "packages/clinicare_core/src"), str(UP / "benchmark/scripts")]
import build_tasks as authors  # noqa: E402  their prompt, rubric and label-rule code
from clinicare_core import task_id  # noqa: E402

SCHEMA = json.loads((HERE / "schema.json").read_text())
TYPES = {"BIGINT": pa.int64(), "DOUBLE": pa.float64(), "VARCHAR": pa.string(), "BOOLEAN": pa.bool_(),
         "DATE": pa.date32(), "TIMESTAMP": pa.timestamp("us")}
LABELS = {"YES": "Yes", "NO": "No", "INDETERMINATE_LACK_OF_DATA": "Indeterminate – lack of data",
          "INDETERMINATE_MEDICAL_AMBIGUITY": "Indeterminate – medical ambiguity"}


def put(table, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table.replace_schema_metadata(None), path, compression="zstd")


def real():
    """The authors' cohort over the Parquet tree their build_local.py makes."""
    tree, cohort = a.data / "clinicare-parquet", a.data / "clinicare-cohort"
    if gone := [t for t in SCHEMA if not (tree / f"{t}.parquet").is_file()]:
        raise SystemExit(f"{len(gone)} of {len(SCHEMA)} tables are missing from the Parquet tree, such as {gone[:4]}")
    with open(cohort / "full750.csv", newline="") as f:
        rows = [{**{k: str(v) for k, v in json.loads(r["params_json"]).items()}, **r} for r in csv.DictReader(f)]

    def write(subject, out):
        """Only this patient's rows, and the dictionary tables whole: the agent cannot read anyone else."""
        for t in SCHEMA:
            d = ds.dataset(tree / f"{t}.parquet")
            table = d.to_table(filter=ds.field("subject_id") == subject) if "subject_id" in d.schema.names \
                else d.to_table()
            put(table, out / f"{t}.parquet")
    return rows, write, a.data / "clinicare-corpus"


def invented():
    """Four invented patients in the shape of the 41 tables. Their subject ids start with 9; real ones start with 1."""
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
        rows["hosp/labevents"] = [dict(labevent_id=s * 10 + i, subject_id=s, hadm_id=h, itemid=50912, charttime=day(d),
                                       storetime=day(d, 9), value=str(v), valuenum=v, valueuom="mg/dL")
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
    rows = [dict(scenario_id=c, subject_id=str(s), hadm_id=str(s - 70000000), expected_label=x) for c, s, x in cohort]

    def write(subject, out):
        for t, cols in SCHEMA.items():
            schema = pa.schema([(c, TYPES[k]) for c, k in cols])
            put(pa.Table.from_pylist(common.get(t) or data[subject][t], schema=schema), out / f"{t}.parquet")
    return rows, write, UP / "benchmark/corpus_public"


made_up = a.set == "made-up"
rows, write_patient, corpus_dir = invented() if made_up else real()
folders = {tomllib.loads((d / "scenario.toml").read_text())["id"]: d
           for d in sorted((UP / "benchmark/_scenarios").iterdir()) if (d / "scenario.toml").is_file()}
gold_docs = authors.load_policy_gold()
corpus = {p.name: p.read_text() for p in sorted(corpus_dir.glob("*.md")) if p.name != "README.md"}
if not made_up and (gone := {d for docs in gold_docs.values() for d in docs} - set(corpus)):
    raise SystemExit(f"{len(gone)} governing guideline files are missing from {corpus_dir}")
tail = ("\n\n" + (UP / "benchmark/_template/instruction_appendix.md").read_text()
        + "\n\n" + (UP / "benchmark/_template/instruction_policy.md").read_text()
        + (HERE / "instruction-no-mcp.md").read_text())

truth, theirs_by_case = {}, {}
with (a.out / "cases.jsonl").open("w", encoding="utf-8") as out:
    for n, row in enumerate(rows, 1):
        folder = folders[row["scenario_id"]]
        sc = tomllib.loads((folder / "scenario.toml").read_text())
        theirs = task_id(sc["id"], sc["params"], row)
        if row.get("task_id", theirs) != theirs:
            raise SystemExit(f"a task id in the cohort file does not match its parameters ({sc['id']})")
        # Their id ends in an unsalted hash of the patient and the parameters, which can be turned back by trying
        # every patient id, so it is not a case id here and never becomes a container name. Cases are numbered in
        # the order of the cohort file, and the map to their ids stays in score/, on this machine.
        case = f"{n:03d}"
        label = row["expected_label"]
        query = authors.render_prompt(sc["prompt"], sc["params"], row, theirs)
        out.write(json.dumps({"template": sc["id"], "case": case,
                              "values": {"query": query + tail, "id": f"{sc['id']}-{case}",
                                         "about": sc["description"]}}, ensure_ascii=False) + "\n")
        files = a.out / "files" / f"{sc['id']}-{case}"
        env, tests = files / "environment", files / "tests"
        shutil.copytree(UP / "packages/mimic_tools/src/mimic_tools", env / "mimic_tools",
                        ignore=shutil.ignore_patterns("build_local.py", "__pycache__"))
        (env / "policy_corpus").mkdir(parents=True)
        for name, text in corpus.items():
            (env / "policy_corpus" / name).write_text(text)
        write_patient(int(row["subject_id"]), env / "mimic-data")
        tests.mkdir(parents=True)
        for name in ("judge.py", "evidence.py", "policy_scoring.py"):
            shutil.copy(UP / "benchmark/_template/tests" / name, tests / name)
        (tests / "policy_corpus.json").write_text(json.dumps(corpus))
        docs = gold_docs.get(sc["id"], [])
        bundle = {"task_id": theirs, "scenario_id": sc["id"], "prompt": query,
                  "clinical_question": sc.get("clinical_question", "").strip(),
                  "reference_spec": authors.reference_spec_block(sc), "ground_truth_label": label,
                  "process_rubrics": authors.load_rubrics(folder, sc["id"]), "policy_gold_docs": docs,
                  "policy_expected": bool(docs),
                  "policy_rubrics": authors.load_rubrics(folder, sc["id"], "policy_rubrics.toml", "policy")}
        (tests / "rubrics.json").write_text(json.dumps(bundle, indent=2))
        use = {"SUBJECT": row["subject_id"], "HADM": row.get("hadm_id", ""), "LABEL": LABELS[label],
               "WRONG": LABELS["NO" if label == "YES" else "YES"],
               "DOC": next((d for d in docs if d in corpus), min(corpus))}
        s = files / "solution"
        s.mkdir(parents=True)
        for name in ("solve.sh", "wrong.sh", "broken.sh"):
            text = (HERE / "solution" / name).read_text()
            for k, v in use.items():
                text = text.replace(f"@{k}@", str(v))
            (s / name).write_text(text)
        truth[case] = {"scenario": sc["id"], "label": label}
        theirs_by_case[case] = theirs

# The expected verdict goes to the scorer through `score/`, which no task mounts, and not through the run.
(a.out / "score").mkdir(exist_ok=True)
(a.out / "score" / "truth.json").write_text(json.dumps(truth, indent=1, sort_keys=True))
(a.out / "score" / "upstream-ids.json").write_text(json.dumps(theirs_by_case, indent=1, sort_keys=True))
print(f"clinicare-bench/{a.set}: {len(truth)} questions over {len({r['subject_id'] for r in rows})} patients"
      + (" (invented: nobody real)" if made_up else ""))
