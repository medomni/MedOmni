"""RealICU-Bench: one ICU stay, asked one of the authors' two questions, is one atom task.

The two questions are the two templates. Inside a task the agent answers the stay's windows in order: it asks the
monitor for the next window, answers it, and only then sees what happened. The monitor holds the whole stay and
serves it window by window, so the order cannot be broken and nothing later leaks into an earlier answer.

Every rule about which windows are asked, what each one shows and how an answer is graded is the authors' own code,
imported from their repository rather than copied here.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()

UP = a.data / "realicu-bench"
sys.dont_write_bytecode = True
sys.path.insert(0, str(UP))
from config.config import load_protocol  # noqa: E402
from dataset.labels import action_targets, collect_action_targets, load_labels, window_interval  # noqa: E402
from dataset.loader import RealICUDataset  # noqa: E402
from evaluation.active_risks import risk_texts  # noqa: E402
from experiments.contexts import current_events  # noqa: E402
from experiments.runtime import observation_windows, select_with_stride  # noqa: E402
from prompts.predictor_prompts import get_patient_status_prediction_prompt, get_recommendation_action_prompt  # noqa: E402,E501
from utils.event_format import format_event_line  # noqa: E402

# The settings of the authors' own example configurations.
OPTIONS = dict(current_window_hours=0.5, include_pre_icu_data=False, use_first_n_hours_after_icu=None,
               pre_icu_history_hours=48, pre_icu_discharge_summaries=2,
               excluded_event_codes=["NOTE_DISCHARGESUMMARY", "META_DEATH", "LEAVE_ICU", "LEAVE_HOSPITALIZATION"])
STRIDE, TOP_K, HORIZON = 1, 5, 1
KINDS = {"status": dict(task="patient_status", scorers=["patient_status", "active_risks"]),
         "actions": dict(task="recommendation", scorers=["recommendation"])}


def key(w):
    return round(w["hours_since_admission"], 6), round(w["hours_since_admission"] + w["current_window_hours"], 6)


def asked_windows(task, payload, windows):
    """Which windows are asked: the rule inside `process` of the authors' experiments/predict.py."""
    place, eligible, positives = {key(w): i for i, w in enumerate(windows)}, [], {}
    for label in payload["window_outputs"]:
        has, interval = label["label_availability"], window_interval(payload, label)
        if task == "patient_status":
            ok = has["patient_status"] or has["active_risks"]
        else:
            positives[interval] = action_targets(payload, label)[0]
            ok = has["recommended_action"] and bool(label["reference_labels"]["action_review"]["evaluations"])
        if ok and interval in place:
            eligible.append((label, place[interval], interval))
    chosen = select_with_stride(eligible, STRIDE)
    if task == "recommendation":
        chosen = [c for c in chosen if c[1] > 0 and collect_action_targets(positives, c[2][0], HORIZON)]
    return [(label, i) for label, i, _ in chosen]


def scoreable(scorer, payload, label):
    """Does the authors' evaluator score this window? It stops with an error when it finds none."""
    has = label["label_availability"]
    if scorer == "patient_status":
        return has["patient_status"]
    if scorer == "active_risks":
        return has["active_risks"] and bool(risk_texts(label["reference_labels"]["patient_assessment"]["active_risks"]))
    return bool(action_targets(payload, label)[0])


def answers_for(task, payload, label):
    """The text of a right and a wrong answer to one window, in the authors' own answer shape."""
    refs = label["reference_labels"]
    if task == "patient_status":
        truth = refs["patient_assessment"]["overall"]["label"]
        truth = truth if label["label_availability"]["patient_status"] else "insufficient_data"
        risks = risk_texts(refs["patient_assessment"]["active_risks"]) \
            if label["label_availability"]["active_risks"] else []
        make = lambda s, r: {"patient_assessment": {"overall": {"label": s, "rationale": "x"},  # noqa: E731
                                                    "active_risks": [{"risk_name": x} for x in r]}}
        return make(truth, risks), make("improving" if truth != "improving" else "deteriorating",
                                        ["The parking ticket has expired"])
    actions, _ = action_targets(payload, label)
    make = lambda xs: {"recommended_actions": [{"action_name": n, "action_description": d} for n, d in xs],  # noqa: E731,E501
                       "red_flags": []}
    return make([(x["action_name"], x["action_description"]) for x in actions]), \
        make([("Repaint the parking garage", "Choose a blue paint")])


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, sort_keys=True))


made_up = a.set == "made-up"
data = RealICUDataset(str(a.data / ("realicu-hf" if made_up else "realicu")), "gold")
codes = load_protocol("realicu-v1")["actionable_event_codes"]
prompts = {"status": get_patient_status_prediction_prompt().format(context=""),
           "actions": get_recommendation_action_prompt(TOP_K, HORIZON).replace("{context}", "")}

stays = {}
with (a.out / "cases.jsonl").open("w", encoding="utf-8") as out:
    for number, stay in enumerate(data.stays["stay_id"], 1):
        payload = load_labels(data.labels_dir / f"{stay}.json")
        windows = observation_windows(data, stay, OPTIONS)[1]
        for kind, k in KINDS.items():
            asked = asked_windows(k["task"], payload, windows)
            scorers = [s for s in k["scorers"] if any(scoreable(s, payload, label) for label, _ in asked)]
            if not scorers:
                continue  # there is nothing here the authors' own scorer would score
            case, served, before = f"s{number:03d}", [], 0
            for label, i in asked:
                shape = lambda w, ev: {"start": w["current_window_start"][:16].replace("T", " "),  # noqa: E731
                                       "end": w["current_window_end"][:16].replace("T", " "),
                                       "events": [format_event_line(e) for e in ev]}
                served.append({**shape(windows[i], current_events(windows[i], k["task"], codes)),
                               "new_history": [shape(w, w["current_events"]) for w in windows[before:i]]})
                before = i
            out.write(json.dumps({"template": kind, "case": case,
                                  "values": {"id": f"{kind}-{case}", "timeout": str(600 + 120 * len(asked)),
                                             "prompt": prompts[kind].split("## CLINICAL CONTEXT")[0].strip()}},
                                 ensure_ascii=False) + "\n")
            files = a.out / "files" / f"{kind}-{case}"
            # The authors' code runs in the grader. Their agents and experiments are not needed there.
            shutil.copytree(UP, files / "tests/upstream",
                            ignore=shutil.ignore_patterns("agents", "experiments", "__pycache__", ".git", ".github"))
            write(files / "environment/monitor/stay.json", {"asked": served})
            write(files / "tests/asked.json", {"task": k["task"], "scorers": scorers, "top_k": TOP_K,
                                               "asked": [label["sample_id"] for label, _ in asked]})
            write(files / f"tests/labels/{stay}.json", payload)
            pairs = [answers_for(k["task"], payload, label) for label, _ in asked]
            write(files / "solution/solve.json", [json.dumps(r, ensure_ascii=False) for r, _ in pairs])
            write(files / "solution/wrong.json", [json.dumps(w) for _, w in pairs])
            write(files / "solution/broken.json", ["I think the patient is fine {" for _ in pairs])
            stays.setdefault(case, {})[kind] = {"windows": len(asked), "observation_windows": len(windows),
                                                "scorers": scorers}

# How many windows each task asks, for the scorer. The stay's own id is not here: a case is numbered, not named.
# The authors' own evaluation package goes beside score.py too, so that the set score is theirs and not a rewrite.
(a.out / "score").mkdir(exist_ok=True)
for part in ("evaluation", "utils", "config", "dataset", "prompts"):
    if (UP / part).is_dir():
        shutil.copytree(UP / part, a.out / "score" / "upstream" / part,
                        ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
(a.out / "score" / "asked.json").write_text(json.dumps(stays, indent=1, sort_keys=True))
print(f"realicu-bench/{a.set}: {len(stays)} stays, "
      f"{sum(len(v) for v in stays.values())} atom tasks, "
      f"{sum(w['windows'] for v in stays.values() for w in v.values())} windows"
      + (" (the authors' five made-up patients)" if made_up else ""))
