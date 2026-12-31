"""The authors' evaluator on the clinic's record of requests and the agent's answer."""
import json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "stubs"), str(HERE / "upstream")]
from agents.AgentAction import AgentAction
from evaluators.appendicitis_evaluator import AppendicitisEvaluator
from evaluators.cholecystitis_evaluator import CholecystitisEvaluator
from evaluators.diverticulitis_evaluator import DiverticulitisEvaluator
from evaluators.pancreatitis_evaluator import PancreatitisEvaluator

EVALUATORS = {"appendicitis": AppendicitisEvaluator, "cholecystitis": CholecystitisEvaluator,
              "diverticulitis": DiverticulitisEvaluator, "pancreatitis": PancreatitisEvaluator}
STOPPED = "Agent stopped due to iteration limit or time limit."  # langchain's words when the authors' loop runs out


def read_answer(path):
    if not path.is_file():
        return "no_answer", ""
    try:
        a = json.loads(path.read_text())
        d, t = a["diagnosis"], a["treatment"]
        assert isinstance(d, str) and isinstance(t, str) and d.strip()
    except Exception:
        return "bad_format", ""
    return "graded", f"Final Diagnosis: {d}\nTreatment: {t}"


def read_record(path):
    rows = [json.loads(x) for x in path.read_text().splitlines()]
    assert rows and rows[0]["event"] == "open", "the clinic never opened"
    assert not any(r["event"] == "crash" for r in rows), "the clinic crashed"
    calls = [r for r in rows if r["event"] == "call"]
    steps = [(AgentAction(tool=r["tool"], tool_input=r["tool_input"], log=r["log"], custom_parsings=r["custom_parsings"]), r["observation"]) for r in calls]
    return steps, rows[0]["limit"]


def grade(record, answer, truth):
    steps, limit = read_record(Path(record))
    status, prediction = read_answer(Path(answer))
    if len(steps) >= limit:
        prediction = STOPPED
    ev = EVALUATORS[truth["pathology"]]()
    out = ev._evaluate_agent_trajectory(prediction=prediction, input="", reference=tuple(truth["reference"]), agent_trajectory=steps)
    return {"status": status, "pathology": truth["pathology"], "lab_categories": len(ev.required_lab_tests), "over_limit": len(steps) >= limit, **out}


if __name__ == "__main__":
    record, answer, truth, out = map(Path, sys.argv[1:5])
    d = grade(record, answer, json.loads(truth.read_text()))
    # Every number the authors' set scores are made of, as named rewards: score.py is given the run folder only.
    rewards = {"reward": d["scores"]["Gracious Diagnosis"], "graded": int(d["status"] == "graded"),
               "over_limit": int(d["over_limit"]), "lab_categories": d["lab_categories"],
               "unnecessary_laboratory_tests": len(d["answers"]["Unnecessary Laboratory Tests"]),
               "unnecessary_imaging": len(d["answers"]["Unnecessary Imaging"]),
               "treatment_required": sum(d["answers"]["Treatment Required"].values()),
               "treatment_requested": sum(v and d["answers"]["Treatment Requested"][t]
                                          for t, v in d["answers"]["Treatment Required"].items())}
    rewards.update({k.lower().replace(" ", "_"): v for k, v in d["scores"].items()})
    (out / "reward.json").write_text(json.dumps(rewards))
