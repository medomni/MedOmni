"""Write the 200 invented ICU stays that AgentRx is run on here: `python make.py <folder>`.

Everything in them is made up from this file. No real patient is described, and no value is copied from MIMIC-IV or
fitted to it. The authors' own cohort needs MIMIC-IV-Note 2.2 and drops every stay with no discharge note, so it
cannot be built on a machine without that data; this stands in its place, and no number from it means anything.

One invented feature, the severity in the radiology report, carries the label, so that a model which reads the data
can do better than chance. The stays are drawn from one seed, so every run of this writes the same files.
"""
from __future__ import annotations

import csv
import io
import random
import sys
from pathlib import Path

#: The 17 variables the authors take from chartevents, labevents and outputevents.
VARIABLES = ("heart_rate", "sbp", "dbp", "mbp", "resp_rate", "temperature", "spo2", "glucose", "creatinine", "bun",
             "sodium", "potassium", "chloride", "bicarbonate", "hemoglobin", "wbc", "urine_output")
SEED = 20261217
STAYS = 200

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


def events(rng: random.Random, severity: int) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["hour", *VARIABLES])
    for hour in range(48):
        w.writerow([hour] + [f"{rng.uniform(0, 100) + 4 * severity:.1f}" for _ in VARIABLES])
    return out.getvalue()


def write(root: Path) -> int:
    """Write every stay under `root/stays/<id>/`. Returns how many were written."""
    rng = random.Random(SEED)
    for n in range(STAYS):
        case = f"s{n:04d}"
        severity = rng.randint(0, 10)
        label = int(rng.random() < severity / 12)
        summary = SUMMARY.format(age=rng.randint(18, 95), sex=rng.choice(["M", "F"]), group=rng.randint(1, 5),
                                 case=case, complaint=rng.randint(1, 20), days=rng.randint(1, 9), op=rng.randint(1, 30))
        folder = root / "stays" / case
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "summary.txt").write_text(summary, encoding="utf-8")
        (folder / "radiology.txt").write_text(REPORT.format(case=case, severity=severity), encoding="utf-8")
        (folder / "events.csv").write_text(events(rng, severity), encoding="utf-8")
        (folder / "label.txt").write_text(f"{label}\n", encoding="utf-8")  # the answer lives in the data, never in the recipe
    return STAYS


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("usage: make.py <folder>")
    root = Path(sys.argv[1])
    print(f"wrote {write(root)} invented stays under {root / 'stays'}")


if __name__ == "__main__":
    main()
