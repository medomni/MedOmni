"""A complete dummy MIMIC-IV: whole invented patients, enough of each answer for every MIMIC-IV task (n20 cohorts).

Everything here is made up from this file: no value is copied from MIMIC-IV or fitted to it. Each patient has one
hospital admission through the emergency department, with vital signs, laboratory results, clinic measurements, a
chest film and an ECG. The answers are spread evenly and independently, so no answer follows from another:

- five diagnoses, coded at discharge;
- death in hospital, a stay over 7 days, intensive care from hour 30, and, for those who go home, readmission and a
  return to the emergency department;
- chronic kidney disease: two creatinine values 100 days or more apart, both high or both normal;
- a film before the admission, which the radiology task balances on.

There are no bedside waveforms (MIMIC-IV-WDB).
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

DIAGNOSES = ("N179", "I639", "D696", "I509", "A419")
LABS = {  # itemid -> (name, unit, low, high): ordinary adult values
    "50912": ("Creatinine", "mg/dL", 0.6, 0.9), "51006": ("Urea Nitrogen", "mg/dL", 8, 20),
    "50971": ("Potassium", "mEq/L", 3.6, 5.0), "50983": ("Sodium", "mEq/L", 136, 145),
    "50902": ("Chloride", "mEq/L", 98, 106), "50882": ("Bicarbonate", "mEq/L", 22, 28),
    "50931": ("Glucose", "mg/dL", 75, 140)}
STUDY = 50000000


def complete(raw_root: Path, subjects: dict, rng) -> None:
    from medomni.pipeline.families.dummy.patients import between, spread, write_table

    raw, g, people = Path(raw_root), rng, sorted(subjects.items())
    n = len(people)
    has = {code: spread(g, n) for code in DIAGNOSES}
    dies, long, icu, ckd, film_before = (spread(g, n) for _ in range(5))
    home = [i for i in range(n) if not dies[i]]  # only they can come back
    again = {k: dict(zip(home, spread(g, len(home), 4))) for k in ("readmission", "revisit")}  # three in four do
    t = {k: [] for k in ("patients", "admissions", "diagnoses", "icustays", "edstays", "triage", "vitals", "labs", "omr",
                         "films")}

    def stamp(x):
        return x.strftime("%Y-%m-%d %H:%M:%S")

    for i, (s, t0) in enumerate(people):
        sex, visit, leaves = "FM"[i % 2], 9_910_000_001 + 10 * i, t0 + timedelta(days=11 if long[i] else 4)
        stay = 9_930_000_001 + 10 * i
        t["patients"].append({"subject_id": s, "gender": sex, "anchor_age": int(g.integers(30, 76)),
                              "anchor_year": t0.year, "anchor_year_group": "dummy", "dod": ""})

        def admission(hadm, start, end, died):
            t["admissions"].append({
                "subject_id": s, "hadm_id": hadm, "admittime": stamp(start), "dischtime": stamp(end),
                "deathtime": stamp(end) if died else "", "admission_type": "EW EMER.",
                "admission_location": "EMERGENCY ROOM", "discharge_location": "DIED" if died else "HOME",
                "insurance": "Other", "language": "English", "marital_status": "", "race": "UNKNOWN",
                "edregtime": stamp(start - timedelta(hours=5)), "edouttime": stamp(start), "hospital_expire_flag": int(died)})

        def ed(stay_id, hadm, start):
            t["edstays"].append({"subject_id": s, "hadm_id": hadm, "stay_id": stay_id, "intime": stamp(start),
                                 "outtime": stamp(start + timedelta(hours=5)), "gender": sex, "race": "UNKNOWN",
                                 "arrival_transport": "WALK IN", "disposition": "ADMITTED" if hadm else "HOME"})
            signs = lambda: {"temperature": between(g, 97.2, 99.0), "heartrate": int(g.integers(62, 98)),  # noqa: E731
                             "resprate": int(g.integers(12, 20)), "o2sat": int(g.integers(95, 100)),
                             "sbp": int(g.integers(102, 135)), "dbp": int(g.integers(62, 84))}
            t["triage"].append({"subject_id": s, "stay_id": stay_id, **signs(), "pain": int(g.integers(0, 6)),
                                "acuity": 3, "chiefcomplaint": "Dummy complaint"})
            t["vitals"] += [{"subject_id": s, "stay_id": stay_id, "charttime": stamp(start + timedelta(hours=h)), **signs(),
                             "rhythm": "", "pain": ""} for h in (1, 3)]

        def lab(itemid, at, value=None, hadm=""):
            _, unit, low, high = LABS[itemid]
            t["labs"].append({"subject_id": s, "hadm_id": hadm, "itemid": itemid, "charttime": stamp(at),
                              "valuenum": between(g, low, high, 2) if value is None else value, "valueuom": unit})

        ed(stay, visit, t0 - timedelta(hours=5))
        admission(visit, t0, leaves, bool(dies[i]))
        t["diagnoses"] += [{"subject_id": s, "hadm_id": visit, "seq_num": k + 1, "icd_code": c, "icd_version": 10}
                           for k, c in enumerate(c for c in DIAGNOSES if has[c][i])]
        if icu[i]:
            start = t0 + timedelta(hours=30)
            t["icustays"].append({"subject_id": s, "hadm_id": visit, "stay_id": stay + 1, "intime": stamp(start),
                                  "outtime": stamp(start + timedelta(days=2)), "los": 2.0})
        if again["readmission"].get(i):
            back = leaves + timedelta(days=12)
            admission(visit + 1, back, back + timedelta(days=2), False)
        if again["revisit"].get(i):
            ed(stay + 2, "", leaves + timedelta(days=6))
        high = lambda: between(g, 2.2, 3.4, 2) if ckd[i] else None  # noqa: E731
        lab("50912", t0 - timedelta(days=120), high())
        for h in (3, 14, 50):  # the last is after every prediction time but the kidney task's: a leakage check's canary
            for itemid in LABS:
                lab(itemid, t0 + timedelta(hours=h), high() if itemid == "50912" else None, visit)
        for k, (name, value) in enumerate((("Blood Pressure", f"{int(g.integers(105, 130))}/{int(g.integers(64, 82))}"),
                                           ("BMI (kg/m2)", between(g, 19, 29)), ("Weight (Lbs)", between(g, 120, 210)))):
            t["omr"].append({"subject_id": s, "chartdate": (t0 - timedelta(days=60)).strftime("%Y-%m-%d"), "seq_num": k + 1,
                             "result_name": name, "result_value": value})
        for k, at in enumerate([t0 - timedelta(days=20)] * film_before[i] + [t0 + timedelta(hours=2)]):
            t["films"].append({"dicom_id": f"dummy-dicom-{i + 1}-{k + 1}", "subject_id": s, "study_id": STUDY + 10 * i + k,
                               "PerformedProcedureStepDescription": "CHEST (PA AND LAT)", "ViewPosition": "PA",
                               "Rows": 128, "Columns": 128, "StudyDate": at.strftime("%Y%m%d"),
                               "StudyTime": at.strftime("%H%M%S") + ".000"})

    core, ed_ = raw / "core/hosp", raw / "ed/ed"
    write_table(core / "patients.csv.gz", t["patients"])
    write_table(core / "admissions.csv.gz", t["admissions"])
    write_table(core / "diagnoses_icd.csv.gz", t["diagnoses"])
    write_table(core / "labevents.csv.gz", sorted(t["labs"], key=lambda r: (r["subject_id"], r["charttime"], r["itemid"])))
    write_table(core / "d_labitems.csv.gz", [{"itemid": k, "label": v[0], "fluid": "Blood", "category": "Chemistry"}
                                             for k, v in sorted(LABS.items())])
    write_table(core / "omr.csv.gz", t["omr"])
    write_table(raw / "core/icu/icustays.csv.gz", t["icustays"])
    write_table(ed_ / "edstays.csv.gz", t["edstays"])
    write_table(ed_ / "triage.csv.gz", t["triage"])
    write_table(ed_ / "vitalsign.csv.gz", t["vitals"])
    write_table(raw / "cxr/mimic-cxr-2.0.0-metadata.csv.gz", t["films"])
    _films(raw, t["films"])


def _films(raw: Path, films: list[dict]) -> None:
    """Each film as MIMIC-CXR-JPG stores it: a pattern of greys, not a chest."""
    import tempfile

    from PIL import Image

    from medomni.pipeline.families import get
    from medomni.pipeline.families.dummy import make_dummy

    family = get("cxr-radiograph-2d")
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(films):
            s = str(f["subject_id"])
            to = raw / f"cxr/files/p{s[:2]}/p{s}/s{f['study_id']}/{f['dicom_id']}.jpg"
            to.parent.mkdir(parents=True, exist_ok=True)
            Image.open(make_dummy(family, i, tmp, "film")).convert("L").save(to, quality=90)
