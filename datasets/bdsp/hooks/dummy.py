"""A complete dummy BDSP: enough of each answer for every BDSP task (n20 cohorts).

Everything here is made up from this file: no value is copied from BDSP or fitted to it. The nights themselves are the
`psg` hook's dummy recordings; this writes who the patients are, how each night was scored, and the diagnoses. The
answers are spread evenly and independently.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

EPOCHS = 120  # one hour, in 30 s epochs


def complete(raw_root: Path, subjects: dict, rng) -> None:
    import csv

    import pyarrow as pa
    import pyarrow.parquet as pq

    from medomni.pipeline.families.dummy.patients import between, spread, write_table

    raw, g, people = Path(raw_root), rng, sorted(subjects.items())
    n = len(people)
    old, black, dies, heart, mood, awake, no_rem, no_deep, arousals, limbs = (spread(g, n) for _ in range(10))
    apnoea = spread(g, n, 4)
    index = next(raw.glob("_index/psg-metadata/*.csv"))
    with open(index, newline="", encoding="utf-8") as f:
        nights = {r["BDSPPatientID"]: r for r in csv.DictReader(f)}
    diagnoses, who = [], []
    for i, (s, t0) in enumerate(people):
        nights[s]["AgeAtVisit"] = int(g.integers(66, 85) if old[i] else g.integers(25, 64))
        wake = int(g.integers(30, 44) if awake[i] else g.integers(6, 18))
        sleep = EPOCHS - wake
        rem, deep = int(sleep * (0.08 if no_rem[i] else 0.22)), int(sleep * (0.04 if no_deep[i] else 0.18))
        light = int(sleep * 0.1)
        stages = ["W"] * wake + ["N1"] * light + ["N2"] * (sleep - rem - deep - light) + ["N3"] * deep + ["R"] * rem
        hours = sleep * 30 / 3600
        per_hour = lambda low, high: round(hours * between(g, low, high))  # noqa: E731
        low, high = ((0, 3), (7, 13), (18, 27), (34, 60))[apnoea[i]]
        events = (["Hypopnea"] * per_hour(low, high) + ["Resp Arousal"] * per_hour(*((18, 30) if arousals[i] else (2, 12)))
                  + ["LM"] * per_hour(*((18, 40) if limbs[i] else (0, 12))))
        h5 = next(raw.glob(f"PSG/**/sub-{s}_*.h5"))
        write_table(h5.with_name(h5.name.replace(".h5", "_scores.csv")), [{"Sleep_Stage": x} for x in stages])
        write_table(h5.with_name(h5.name.replace(".h5", "_events.csv")), [{"Event": x} for x in events], ["Event"])
        who.append({"bdsp_patient_id": s, "race": "African American  or Black" if black[i] else "Caucasian or White",
                    "shifted_date_of_death": (t0 + timedelta(days=90)).strftime("%Y-%m-%d") if dies[i] else ""})
        diagnoses += [{"bdsp_patient_id": s, "dx_code_icd_10": code, "dx_cd_icd9": "",
                       "shifted_dx_time_date": (t0 - timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")}
                      for code, has in (("I50.9", heart[i]), ("F32.9", mood[i])) if has]
    write_table(index, list(nights.values()))
    for folder, rows in (("demographics", who), ("diagnosis", diagnoses)):
        to = next(raw.glob(f"_index/ehr_labels/{folder}/*.parquet"))
        pq.write_table(pa.table({c: [str(r[c]) for r in rows] for c in rows[0]}), to)
