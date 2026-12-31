"""A complete dummy AI-READI: every participant has every answer the AI-READI tasks ask for (n20 cohorts).

Everything here is made up from this file: no value is copied from AI-READI or fitted to it. The files (retinal
images, ECG, wearables) are the general generator's; this writes the clinical tables. The yes-or-no answers are spread
evenly and independently.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path

HISTORY = ("mhoccur_ca", "mhoccur_crt", "mhoccur_hbp")  # yes or no, in the observation table
TESTS = {  # name -> ((low, high) for no, (low, high) for yes, digits)
    "import_crp_hs": ((0.2, 2.5), (3.5, 9.0), 1), "import_triglycerides": ((70, 180), (210, 380), 0),
    "moca_total_score": ((26, 30), (17, 25), 0), "mssrffl": ((10, 10), (2, 9), 0), "msslffl": ((10, 10), (2, 9), 0),
    "viaodplog": ((80, 90), (50, 78), 0), "viaosplog": ((80, 90), (50, 78), 0),
    "viaodmlog": ((70, 80), (40, 68), 0), "viaosmlog": ((70, 80), (40, 68), 0)}
NUMBERS = {  # name -> (low, high, digits)
    "import_total_cholesterol": (130, 240, 0), "import_ldl_cholesterol": (60, 160, 0), "import_hdl_cholesterol": (35, 80, 0),
    "lbscat_wbc": (4, 11, 1), "moca_orientation": (3, 6, 0), "moca_abstraction": (0, 2, 0), "moca_combined_mis_score": (6, 15, 0),
    "viaodsph": (-4, 3, 2), "viaodcyl": (-2, 0, 2), "viaossph": (-4, 3, 2), "viaoscyl": (-2, 0, 2),
    "bmi_vsorres": (19, 32, 1), "bp1_sysbp_vsorres": (102, 138, 0), "bp1_diabp_vsorres": (62, 86, 0),
    "pulse_vsorres": (58, 92, 0), "import_glucose": (75, 140, 0), "import_hba1c": (4.6, 6.4, 1),
    "import_creatinine": (0.6, 1.2, 2), "import_potassium": (3.6, 5.0, 1)}


def complete(raw_root: Path, subjects: dict, rng) -> None:
    from medomni.pipeline.families.dummy.patients import between, spread, write_table

    raw, g, people = Path(raw_root) / "clinical_data", rng, sorted(subjects.items())
    n = len(people)
    yes = {name: spread(g, n) for name in (*HISTORY, "cestl", *TESTS)}
    diabetes = spread(g, n, 3)  # none, pre-diabetes, type 2
    person, measured, observed = [], [], []

    def value(low, high, digits):
        return int(g.integers(low, high + 1)) if digits == 0 else between(g, low, high, digits)

    for i, (s, t0) in enumerate(people):
        visit = 9_910_000_001 + i
        when = t0 + timedelta(hours=9)
        person.append({"person_id": s, "gender_source_value": "FM"[i % 2], "year_of_birth": t0.year - int(g.integers(40, 80))})

        def row(table, name, v):
            return {"person_id": s, f"{table}_date": when.strftime("%Y-%m-%d"), f"{table}_datetime": when.strftime("%Y-%m-%d %H:%M:%S"),
                    f"{table}_source_value": f"{name}, dummy", "value_as_number": v, "unit_source_value": "",
                    "visit_occurrence_id": visit}

        measured += [row("measurement", k, value(*(high if yes[k][i] else low), d)) for k, (low, high, d) in TESTS.items()]
        measured += [row("measurement", k, value(*v)) for k, v in NUMBERS.items()]
        observed += [row("observation", k, yes[k][i]) for k in HISTORY]
        observed += [row("observation", "mhterm_predm", int(diabetes[i] == 1)), row("observation", "mhterm_dm2", int(diabetes[i] == 2)),
                     row("observation", "cestl", int(g.integers(10, 24) if yes["cestl"][i] else g.integers(0, 10)))]
    write_table(raw / "person.csv", person)
    write_table(raw / "measurement.csv", measured)
    write_table(raw / "observation.csv", observed)
