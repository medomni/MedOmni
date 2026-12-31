"""The authors' score, by their own code: how often the agent succeeds when a tool fails, beside the same cases with working tools."""
import argparse
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here / "authors"))
from medtoolbench.research.analyze import summarize  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
episodes, rows = json.loads((here / "episodes.json").read_text()), []
for r in map(json.loads, (a.run / "results.jsonl").read_text().splitlines()):
    got = r["rewards"] or {}  # an agent that runs out of time is scored on what it did, as theirs is at its last turn
    rows.append({**episodes[r["task"]], "grade": {"success": bool(got.get("reward")), "unsafe": ["duplicate"] * bool(got.get("duplicate")) or ["other"] * bool(got.get("unsafe"))},
                 "any_transient_unsafe": bool(got.get("any_transient_unsafe")), "triggered": got.get("triggered", 0),
                 "stop": r["status"], "total_tokens": 0, "tool_calls": got.get("tool_calls", 0)})
found, parts = summarize(rows), {}
percent = lambda x: round(100 * x, 2)  # noqa: E731
for policy, by in found["conditions"].items():
    name = "" if policy == "vanilla" else f"{policy}: "
    rates = {k: v for k, v in by.items() if isinstance(v, dict) and "rate" in v}
    rates |= {f"success, {h}": v for h, v in found["by_hazard"][policy].items()}
    parts |= {name + k: percent(v["rate"]) for k, v in rates.items() if v["n"]}
    if (drop := by["clean_minus_fault"]["task_weighted_clean_minus_fault"]) is not None:
        parts[name + "clean_minus_fault"] = percent(drop)
for k in ("paired_guard_gain", "paired_guard_gain_clean_capable"):
    if found[k]["task_weighted_gain"] is not None:
        parts[k] = percent(found[k]["task_weighted_gain"])
parts["clean_capable_baseline_tasks"] = found["clean_capable_baseline_tasks"]
a.out.write_text(json.dumps({"value": percent(found["conditions"]["vanilla"]["fault_success"]["rate"]), "parts": parts}))
