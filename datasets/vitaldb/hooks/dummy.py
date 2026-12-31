"""A complete dummy VitalDB: enough of each answer for every VitalDB task (n20 cohorts).

Everything here is made up from this file: no value is copied from VitalDB or fitted to it. The recordings are
`views.dummy_unit`'s; this writes the case, laboratory and track tables. The answers are spread evenly and
independently. Nobody is anaemic or hyperkalaemic before surgery, as those two tasks require.
"""
from __future__ import annotations

from pathlib import Path

HOUR, DAY = 3600, 86400
TRACKS = ("SNUADC/ART", "SNUADC/ECG_II", "SNUADC/PLETH", "Primus/CO2", "SNUADC/CVP")
LABS = {"hb": (10.5, 15.5, 1), "k": (3.6, 4.9, 1), "cr": (0.6, 1.2, 2), "na": (136, 145, 0), "cl": (98, 106, 0),
        "gluc": (80, 140, 0), "wbc": (4, 10, 1), "plt": (160, 380, 0), "alb": (3.5, 4.8, 1), "bun": (8, 20, 0)}


def complete(raw_root: Path, subjects: dict, rng) -> None:
    from medomni.pipeline.families.dummy.patients import between, spread, write_table

    raw, g, people = Path(raw_root), rng, sorted(subjects)
    n = len(people)
    icu, dies, anaemic, hyperkalaemic = (spread(g, n) for _ in range(4))
    cases, labs, tracks = [], [], []
    for i, s in enumerate(people):
        end = int(g.integers(2, 6)) * HOUR
        days = int(g.integers(5, 12))
        cases.append({"caseid": s, "subjectid": f"DUMMY-S{i + 1}", "casestart": 0, "caseend": end, "opstart": HOUR // 2,
                      "opend": end - HOUR // 2, "adm": -2 * DAY, "dis": days * DAY, "icu_days": int(g.integers(1, 4)) if icu[i] else 0,
                      "death_inhosp": dies[i], "age": int(g.integers(30, 80)), "sex": "FM"[i % 2], "height": between(g, 150, 185),
                      "weight": between(g, 48, 90), "asa": int(g.integers(1, 4)), "emop": 0, "department": "Dummy surgery"})

        def lab(name, at, value=None):
            low, high, digits = LABS[name]
            labs.append({"caseid": s, "dt": at, "name": name, "result": between(g, low, high, digits) if value is None else value})

        for name in LABS:
            lab(name, -DAY)
            lab(name, HOUR)
            special = {"hb": between(g, 6.2, 7.6) if anaemic[i] else None, "k": between(g, 5.7, 6.4) if hyperkalaemic[i] else None,
                       "cr": between(g, 0.6, 3.0, 2)}
            lab(name, end + 20 * HOUR, special.get(name))
        tracks += [{"caseid": s, "tname": x} for x in TRACKS]
    write_table(raw / "clinical_info.csv", cases)
    write_table(raw / "labs.csv", labs)
    write_table(raw / "track_list.csv", tracks)
