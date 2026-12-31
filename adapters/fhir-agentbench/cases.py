"""The authors' 2,931 questions as cases, and the one record store that every task reads."""
import argparse
import ast
import csv
import gzip
import json
import shutil
import sqlite3
import zlib
from pathlib import Path

AUTHORS = ("evaluation_metrics.py", "config.py", "utils/__init__.py", "utils/core_utils.py", "utils/fhir_utils.py", "utils/metrics_utils.py", "utils/sql_to_fhir_utils.py", "LICENSE")
ANSWERS = "final_dataset/questions_answers_sql_fhir.csv"
PATIENT = ("subject", "patient")


def store(source: Path, to: Path) -> None:
    """Every record of the demo in one file, found by type and id, or by type and patient."""
    part = to.with_suffix(".part")
    part.unlink(missing_ok=True)
    db = sqlite3.connect(part)
    db.execute("CREATE TABLE records (type TEXT, id TEXT, patient TEXT, body BLOB, PRIMARY KEY (type, id)) WITHOUT ROWID")
    for f in sorted(source.glob("*.ndjson.gz")):
        with gzip.open(f, "rt", encoding="utf-8") as lines:
            for line in filter(str.strip, lines):
                r = json.loads(line)
                about = next((r[p]["reference"].split("/")[-1] for p in PATIENT if p in r and "reference" in r[p]), None)
                db.execute("INSERT INTO records VALUES (?, ?, ?, ?)", (r["resourceType"], r["id"], about, zlib.compress(line.strip().encode())))
    db.execute("CREATE INDEX by_patient ON records (type, patient, id)")
    db.commit()
    db.close()
    part.replace(to)


def kinds(row):
    """What the small set must cover: source tables, types of evidence, forms of answer, and questions with no hint."""
    evidence = ast.literal_eval(row["true_fhir_ids"])
    answer = row["true_answer"]
    form = ("no answer" if not evidence else "list" if "\n" in answer else "yes or no" if "COUNT(*)>0" in row["sql_query"]
            else "date" if answer[3:7].isdigit() and answer[7:8] == "-" else "text" if answer.startswith("[['") else "number")
    return {("table", row["main_table_name"]), ("evidence", *sorted(evidence)), ("answer", form), ("hint", bool(row["assumption"])),
            ("table and answer", row["main_table_name"], form in ("yes or no", "no answer"))}


def part_of(rows, most=30):
    """The fewest questions, in the authors' order, that cover every kind."""
    left, chosen = set().union(*map(kinds, rows)), []
    while left and len(chosen) < most:
        best = max(rows, key=lambda r: len(kinds(r) & left))
        chosen.append(best["question_id"])
        left -= kinds(best)
    if left:
        raise SystemExit(f"{most} questions do not cover every kind")
    return [r for r in rows if r["question_id"] in chosen]


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
authors = a.data / "fhir-agentbench"
with open(authors / ANSWERS, newline="", encoding="utf-8") as f:
    everything = list(csv.DictReader(f))

records = a.cache / "records-2.1.0.sqlite"
if not records.is_file():
    store(a.data / "mimic-iv-fhir-demo/fhir", records)
(a.out / "shared/records").mkdir()
shutil.copyfile(records, a.out / "shared/records/records.sqlite")

chosen = part_of(everything) if a.set == "small" else everything
with open(a.out / "cases.jsonl", "w") as cases:
    for row in chosen:
        case, evidence = row["question_id"], ast.literal_eval(row["true_fhir_ids"])
        cases.write(json.dumps({"template": "question", "case": case, "values": {
            "question": row["question"], "patient": row["patient_fhir_id"], "assumption": "\n" + row["assumption"] if row["assumption"] else ""}}) + "\n")
        files = a.out / "files" / f"question-{case}"
        theirs = files / "tests/authors"
        for name in AUTHORS:
            (theirs / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(authors / name, theirs / name)
        (theirs / ANSWERS).parent.mkdir()
        with open(theirs / ANSWERS, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, list(row))
            w.writeheader()
            w.writerow(row)
        (files / "tests/question.json").write_text(json.dumps({"question_id": case, "question": row["question"], "assumption": row["assumption"] or None,
                                                                "question_with_context": "", "patient_fhir_id": row["patient_fhir_id"]}))
        (files / "solution").mkdir()
        (files / "solution/answer.txt").write_text(f"The final answer is: {row['true_answer'] if evidence else 'no answer'}\n")
        (files / "solution/evidence.txt").write_text("".join(f"{kind}?_count=50&_id={','.join(ids[n:n + 50])}\n"
                                                               for kind, ids in evidence.items() for n in range(0, len(ids), 50)))
# score.py needs to know which questions have no evidence, for a task that ends with no scores at all
(a.out / "score/no_evidence.json").write_text(json.dumps([f"question-{r['question_id']}" for r in chosen if r["true_fhir_ids"] == "{}"]))
