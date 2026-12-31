"""Invent a small hospital in the exact form of MIMIC-IV 3.1: the same folders, files and columns, and no real person.

The same recipe can then run on this copy and on the licensed one without a changed line. Invented patients have ids that
start with 9, which MIMIC-IV never uses, so nobody can mix them up. The first seven are written by hand, one for each
case that is easy to get wrong.
"""
import csv, gzip, io, random, shutil, sys
from datetime import datetime, timedelta
from pathlib import Path

COLUMNS = {
    "patients": "subject_id,gender,anchor_age,anchor_year,anchor_year_group,dod",
    "admissions": "subject_id,hadm_id,admittime,dischtime,deathtime,admission_type,admit_provider_id,admission_location,discharge_location,insurance,language,marital_status,race,edregtime,edouttime,hospital_expire_flag",
    "labevents": "labevent_id,subject_id,hadm_id,specimen_id,itemid,order_provider_id,charttime,storetime,value,valuenum,valueuom,ref_range_lower,ref_range_upper,flag,priority,comments",
    "diagnoses_icd": "subject_id,hadm_id,seq_num,icd_code,icd_version",
}
POTASSIUM, CREATININE = "50971", "50912"
#: hours in hospital, dies there?, hours of the potassium tests, the value of each (None: the lab gave no number)
BY_HAND = {
    "90000001": (96, False, [2, 24, 30], [4.1, 4.4, 5.9]),  # a test exactly at 24 hours still counts
    "90000002": (96, False, [2, 20, 40], [3.9, None, 4.6]),  # the last test has no number, so the one before it counts
    "90000003": (18, True, [2, 10], [5.8, 6.4]),  # dies before 24 hours: never asked whether they will die
    "90000004": (20, False, [2, 10], [4.0, 4.2]),  # goes home before 24 hours: never asked either
    "90000005": (72, False, [], []),  # no potassium test at all: no lookup question
    "90000006": (200, True, [2, 12, 150], [4.8, 5.1, 6.9]),  # dies later: the last value must not be shown
    "90000007": (72, False, [2, 12, 12], [4.0, 4.3, 4.5]),  # two tests at the same minute: no single right answer
}


def main(out: Path, people: int = 160, seed: int = 11) -> None:
    rng, rows, stay, lab = random.Random(seed), {t: [] for t in COLUMNS}, 80000001, 1
    for n in range(1, people + 1):
        who, year = f"{90000000 + n}", rng.randint(2120, 2180)
        rows["patients"].append(dict(subject_id=who, gender=rng.choice("FM"), anchor_age=rng.randint(30, 90), anchor_year=year))
        start = datetime(year, rng.randint(1, 12), rng.randint(1, 28), rng.randint(0, 23), rng.randint(0, 59))
        for visit in range(1 if who in BY_HAND else rng.randint(1, 2)):
            hours, dies, at, values = BY_HAND.get(who) or (rng.randint(30, 300), rng.random() < .25, None, None)
            if at is None:
                at = sorted(rng.sample(range(1, hours), min(hours // 9, 20)))
                values = [round(rng.gauss(4.9 if dies else 4.2, .45), 1) for _ in at]
            begin = start + timedelta(days=200 * visit)
            end = begin + timedelta(hours=hours)
            rows["admissions"].append(dict(subject_id=who, hadm_id=stay, admittime=begin, dischtime=end, deathtime=end if dies else "", admission_type="EW EMER.",
                                           discharge_location="DIED" if dies else "HOME", hospital_expire_flag=int(dies)))
            rows["diagnoses_icd"].append(dict(subject_id=who, hadm_id=stay, seq_num=1, icd_code=rng.choice(["N179", "I10", "J189"]), icd_version=10))
            tests = [(POTASSIUM, h, v, "mEq/L") for h, v in zip(at, values)] + [(CREATININE, h, round(abs(rng.gauss(1.4, .8)) + .4, 1), "mg/dL") for h in range(3, hours, 24)]
            for item, h, value, unit in tests:
                rows["labevents"].append(dict(labevent_id=lab, subject_id=who, hadm_id=stay, itemid=item, charttime=begin + timedelta(hours=h), storetime=begin + timedelta(hours=h + 2), value="___" if value is None else value,
                                              valuenum="" if value is None else value, valueuom=unit))
                lab += 1
            stay += 1
            if dies:
                rows["patients"][-1]["dod"] = end.date()  # MIMIC-IV has this column too, and it gives the answer away
                break
    shutil.rmtree(out, ignore_errors=True)
    (out / "core/hosp").mkdir(parents=True)
    (out / "core/CHANGELOG.txt").write_text("MIMIC-IV v3.1\nInvented for testing. No real person is in it.\n")
    for table, found in rows.items():
        text = io.StringIO()
        w = csv.DictWriter(text, COLUMNS[table].split(","), restval="", lineterminator="\n")
        w.writeheader(), w.writerows(found)
        (out / f"core/hosp/{table}.csv.gz").write_bytes(gzip.compress(text.getvalue().encode(), mtime=0))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
