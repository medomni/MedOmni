"""RealICU-Bench: one ICU stay, asked one of the authors' two questions, is one atom task.

The two questions are the two templates. Inside a task the agent answers the stay's windows in order: it asks the
monitor for the next window, answers it, and only then sees what happened. The monitor holds the whole stay and
serves it window by window, so the order cannot be broken and nothing later leaks into an earlier answer.

Every rule about which windows are asked, what each one shows and how an answer is graded is the authors' own code,
imported from their repository rather than copied here.
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from medomni.pipeline.construct.templates import Case, TemplateBuilder

# The settings of the authors' own example configurations.
OPTIONS = dict(current_window_hours=0.5, include_pre_icu_data=False, use_first_n_hours_after_icu=None,
               pre_icu_history_hours=48, pre_icu_discharge_summaries=2,
               excluded_event_codes=["NOTE_DISCHARGESUMMARY", "META_DEATH", "LEAVE_ICU", "LEAVE_HOSPITALIZATION"])
STRIDE, TOP_K, HORIZON = 1, 5, 1
KINDS = {"status": dict(task="patient_status", scorers=["patient_status", "active_risks"]),
         "actions": dict(task="recommendation", scorers=["recommendation"])}
#: What the grader does not need of the authors' repository.
NOT_IN_THE_GRADER = ("agents", "experiments", "__pycache__", ".git", ".github")


#: The authors' own top-level modules, which have everyday names.
THEIRS = ("config", "dataset", "evaluation", "experiments", "prompts", "utils")


def authors(clone: Path) -> SimpleNamespace:
    """The authors' own code, imported from your clone. No copy of it lives in this folder.

    Their modules are named `config`, `dataset`, `utils` and so on, and Python keeps an imported module by its name
    alone. One program may build from more than one copy — the whole-set build and the checks' empty copy, for
    instance — so anything of theirs left over from another copy is dropped first, or the second build would read the
    first copy's code.
    """
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(clone)) if str(clone) not in sys.path else None
    for name, module in list(sys.modules.items()):
        if name.split(".")[0] in THEIRS and not str(getattr(module, "__file__", "") or "").startswith(str(clone)):
            del sys.modules[name]
    from config.config import load_protocol
    from dataset.labels import action_targets, collect_action_targets, load_labels, window_interval
    from dataset.loader import RealICUDataset
    from evaluation.active_risks import risk_texts
    from experiments.contexts import current_events
    from experiments.runtime import observation_windows, select_with_stride
    from prompts.predictor_prompts import get_patient_status_prediction_prompt, get_recommendation_action_prompt
    from utils.event_format import format_event_line
    return SimpleNamespace(**{k: v for k, v in locals().items() if k != "clone"})


class Stays(TemplateBuilder):
    name, version = "realicu-bench", "1"

    def cases(self):
        clone = self.data / "realicu-bench"
        up = authors(clone)
        made_up = self.set == "made-up"
        data = up.RealICUDataset(str(self.data / ("realicu-hf" if made_up else "realicu")), "gold")
        codes = up.load_protocol("realicu-v1")["actionable_event_codes"]
        prompts = {"status": up.get_patient_status_prediction_prompt().format(context=""),
                   "actions": up.get_recommendation_action_prompt(TOP_K, HORIZON).replace("{context}", "")}
        # The authors' code runs in the grader, file for file as it is in your clone.
        grader = {f"tests/upstream/{f.relative_to(clone).as_posix()}": f for f in sorted(clone.rglob("*"))
                  if f.is_file() and not set(f.relative_to(clone).parts) & set(NOT_IN_THE_GRADER)}
        for number, stay in enumerate(data.stays["stay_id"], 1):
            payload = up.load_labels(data.labels_dir / f"{stay}.json")
            windows = up.observation_windows(data, stay, OPTIONS)[1]
            for kind, k in KINDS.items():
                asked = asked_windows(up, k["task"], payload, windows)
                scorers = [s for s in k["scorers"] if any(scoreable(up, s, payload, label) for label, _ in asked)]
                if not scorers:
                    continue  # there is nothing here the authors' own scorer would score
                case, served, before = f"s{number:03d}", [], 0
                for label, i in asked:
                    served.append({**shape(up, windows[i], up.current_events(windows[i], k["task"], codes)),
                                   "new_history": [shape(up, w, w["current_events"]) for w in windows[before:i]]})
                    before = i
                pairs = [answers_for(up, k["task"], payload, label) for label, _ in asked]
                yield Case(kind, case,
                           {"id": f"{kind}-{case}", "timeout": str(600 + 120 * len(asked)),
                            "prompt": prompts[kind].split("## CLINICAL CONTEXT")[0].strip()},
                           shown={"environment/monitor/stay.json": text({"asked": served})},
                           hidden={**grader,
                                   "tests/asked.json": text({"task": k["task"], "scorers": scorers, "top_k": TOP_K,
                                                             "asked": [label["sample_id"] for label, _ in asked]}),
                                   f"tests/labels/{stay}.json": text(payload),
                                   "solution/solve.json": text([json.dumps(r, ensure_ascii=False) for r, _ in pairs]),
                                   "solution/wrong.json": text([json.dumps(w) for _, w in pairs]),
                                   "solution/broken.json": text(["I think the patient is fine {" for _ in pairs])},
                           # What the scorer needs of this stay. Its own id is not here: a case is numbered, not named.
                           about={"windows": len(asked), "observation_windows": len(windows), "scorers": scorers})


def key(w):
    return round(w["hours_since_admission"], 6), round(w["hours_since_admission"] + w["current_window_hours"], 6)


def asked_windows(up, task, payload, windows):
    """Which windows are asked: the rule inside `process` of the authors' experiments/predict.py."""
    place, eligible, positives = {key(w): i for i, w in enumerate(windows)}, [], {}
    for label in payload["window_outputs"]:
        has, interval = label["label_availability"], up.window_interval(payload, label)
        if task == "patient_status":
            ok = has["patient_status"] or has["active_risks"]
        else:
            positives[interval] = up.action_targets(payload, label)[0]
            ok = has["recommended_action"] and bool(label["reference_labels"]["action_review"]["evaluations"])
        if ok and interval in place:
            eligible.append((label, place[interval], interval))
    chosen = up.select_with_stride(eligible, STRIDE)
    if task == "recommendation":
        chosen = [c for c in chosen if c[1] > 0 and up.collect_action_targets(positives, c[2][0], HORIZON)]
    return [(label, i) for label, i, _ in chosen]


def scoreable(up, scorer, payload, label):
    """Does the authors' evaluator score this window? It stops with an error when it finds none."""
    has = label["label_availability"]
    if scorer == "patient_status":
        return has["patient_status"]
    if scorer == "active_risks":
        return has["active_risks"] and bool(up.risk_texts(label["reference_labels"]["patient_assessment"]["active_risks"]))
    return bool(up.action_targets(payload, label)[0])


def answers_for(up, task, payload, label):
    """The text of a right and a wrong answer to one window, in the authors' own answer shape."""
    refs = label["reference_labels"]
    if task == "patient_status":
        truth = refs["patient_assessment"]["overall"]["label"]
        truth = truth if label["label_availability"]["patient_status"] else "insufficient_data"
        risks = up.risk_texts(refs["patient_assessment"]["active_risks"]) \
            if label["label_availability"]["active_risks"] else []
        make = lambda s, r: {"patient_assessment": {"overall": {"label": s, "rationale": "x"},  # noqa: E731
                                                    "active_risks": [{"risk_name": x} for x in r]}}
        return make(truth, risks), make("improving" if truth != "improving" else "deteriorating",
                                        ["The parking ticket has expired"])
    actions, _ = up.action_targets(payload, label)
    make = lambda xs: {"recommended_actions": [{"action_name": n, "action_description": d} for n, d in xs],  # noqa: E731,E501
                       "red_flags": []}
    return make([(x["action_name"], x["action_description"]) for x in actions]), \
        make([("Repaint the parking garage", "Choose a blue paint")])


def shape(up, w, events):
    return {"start": w["current_window_start"][:16].replace("T", " "),
            "end": w["current_window_end"][:16].replace("T", " "),
            "events": [up.format_event_line(e) for e in events]}


def text(obj):
    return obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, sort_keys=True)
