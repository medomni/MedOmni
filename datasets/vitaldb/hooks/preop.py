"""Pre-op abnormal flags: `PREOP//HB_LT8` and `PREOP//K_GT5_5`, one event per case whose last value before the end of
the case is already past the post-op task's threshold.

Why a hook: the post-op anaemia and hyperkalaemia tasks must leave out patients who are positive before surgery, or
those answers are automatic. A cohort requirement tests whether a code occurs, not its value, so this hook turns "the
last pre-op haemoglobin is below 8 g/dL" (and "the last pre-op potassium is above 5.5 mmol/L") into a code that a
`none:` requirement can exclude. The event is timed at that last value, which is before the anchor.
"""
from __future__ import annotations

FLAGS = {"LAB//hb": ("PREOP//HB_LT8", lambda v: v < 8.0), "LAB//k": ("PREOP//K_GT5_5", lambda v: v > 5.5)}


def _t(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def derive(rows, raw_root, params: dict) -> list[dict]:
    end, last = {}, {}
    for r in rows:
        if r["code"] == "CASE//END":
            end[r["subject_id"]] = _t(r["time"])
    for r in rows:
        if r["code"] not in FLAGS or r.get("numeric_value") is None:
            continue
        s, t = r["subject_id"], _t(r["time"])
        e = end.get(s)
        if t is None or e is None or t > e:
            continue
        k = (s, r["code"])
        if k not in last or t >= last[k][0]:
            last[k] = (t, r["numeric_value"])
    out = []
    for (s, code), (t, v) in last.items():
        flag, past = FLAGS[code]
        if past(v):
            out.append({"subject_id": s, "time": t, "code": flag})
    return out
