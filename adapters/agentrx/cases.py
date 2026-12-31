"""Invented ICU stays in the authors' layout, because the real cohort cannot be built on this machine.

Everything about the patients here is made up. The authors' dataset creator drops every stay with no discharge note,
and MIMIC-IV-Note 2.2 is not here, so no real cohort can be formed and no published number can be matched. What this
set tests is the protocol: a benchmark whose only score is over the whole set.

Three things in this adapter are ours, not the authors':
  * the patients, the notes, the events and the labels;
  * the answer file, because their model never writes one. Their code takes the next-token scores of Yes and No from
    one forward pass and softmaxes over the two, which an agent cannot do;
  * the question for in-hospital mortality is theirs, word for word, but their prompt asks whether the patient dies in
    the ICU while their label records death anywhere in hospital. The label here follows their label.
"""
import argparse
import csv
import json
import random
from pathlib import Path

#: The 17 variables the authors take from chartevents, labevents and outputevents.
VARIABLES = ("heart_rate", "sbp", "dbp", "mbp", "resp_rate", "temperature", "spo2", "glucose", "creatinine", "bun",
             "sodium", "potassium", "chloride", "bicarbonate", "hemoglobin", "wbc", "urine_output")
QUESTION = "Does this patient die in the ICU?"
SEED = 20261217
STAYS = 200

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
rng = random.Random(SEED)

SUMMARY = """Age: {age}
Sex: {sex}
Ethnicity: INVENTED-GROUP-{group}

History of Present Illness:
Invented patient {case}. Admitted with invented complaint {complaint}, described over {days} days.

Past Medical History:
Invented condition A, invented condition B.

Past Surgical History:
Invented operation {op}.

Social History:
Invented social history line.

Family History:
Invented family history line.

Medications on Admission:
Invented medicine {op}, invented medicine {days}.
"""
REPORT = """INDICATION: invented indication {case}.
FINDINGS: invented finding of severity {severity} out of 10. No real patient is described here.
IMPRESSION: invented impression {severity}.
"""

labels = {}
with open(a.out / "cases.jsonl", "w", encoding="utf-8") as out:
    for n in range(STAYS):
        case = f"s{n:04d}"
        # One invented feature carries the label, so that a model reading the data can do better than chance.
        severity = rng.randint(0, 10)
        y = int(rng.random() < severity / 12)
        out.write(json.dumps({"template": "stay", "case": case, "values": {"question": QUESTION}}) + "\n")
        files = a.out / "files" / f"stay-{case}"
        (files / "environment/data").mkdir(parents=True)
        (files / "tests").mkdir()
        (files / "solution").mkdir()
        (files / "environment/data/summary.txt").write_text(SUMMARY.format(
            age=rng.randint(18, 95), sex=rng.choice(["M", "F"]), group=rng.randint(1, 5), case=case,
            complaint=rng.randint(1, 20), days=rng.randint(1, 9), op=rng.randint(1, 30)))
        (files / "environment/data/radiology.txt").write_text(REPORT.format(case=case, severity=severity))
        with (files / "environment/data/events.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["hour", *VARIABLES])
            for hour in range(48):
                w.writerow([hour] + [f"{rng.uniform(0, 100) + 4 * severity:.1f}" for _ in VARIABLES])
        (files / "solution/solve.sh").write_text(f'#!/bin/bash\nprintf \'{{"probability": {float(y):.1f}}}\' > /workspace/answer.json\n')
        (files / "solution/wrong.sh").write_text(f'#!/bin/bash\nprintf \'{{"probability": {1.0 - y:.1f}}}\' > /workspace/answer.json\n')
        (files / "solution/broken.sh").write_text('#!/bin/bash\nprintf \'{"probability": "quite likely"}\' > /workspace/answer.json\n')
        labels[case] = y

# The truth goes to the scorer, not to the agent: `score/` sits beside score.py and no task mounts it.
(a.out / "score").mkdir(exist_ok=True)
(a.out / "score" / "labels.json").write_text(json.dumps(labels, indent=1, sort_keys=True))
print(f"agentrx/{a.set}: {len(labels)} invented stays, {sum(labels.values())} of them fatal")
