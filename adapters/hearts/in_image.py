"""The part of cases.py that opens the authors' files. A pickle can run code, so this runs in a container with no network:
in_image.py <set>. It writes each case's own files, and the question the authors' code asks."""
import json
import pickle
import sys
from pathlib import Path

sys.path.insert(0, "/tests")
import replay  # noqa: E402

OUT = Path("/out")
COVID = ("healthy", "covid_positive")
#: the labels of each task that has them, so that a wrong answer is one the authors' code can read
LABELS = {"a1c_classification": ("normal", "prediabetes", "diabetes"), "meal_img_classification": ("a.jpg", "b.jpg"), "meal_react_comparison": ("A", "B"),
          "audio_classification": ("speech", "cough", "breathing"), "diagnosis_classification": ("upper_infection", "healthy_cough"),
          "waveform_temporal_direction_detection": ("forward", "reversed"), **{f"{kind}_covid_status_classification{more}": COVID for kind, more in
          (("cough", ""), ("cough", "_symptoms_only"), ("cough", "_with_symptoms"), ("speech", ""))}}


def right(task, exp, truth):
    if task == "meal_react_comparison":  # the truth names both, the answer is the normal one
        return {exp.PRED_KEY: next(k for k, v in truth.items() if v == "Normal")}
    if task == "waveform_temporal_direction_detection":
        return {"direction": LABELS[task][truth], "reason": ""}
    if isinstance(truth, dict) and not hasattr(exp, "NUM_PHASES"):  # several numbers, by name
        return truth
    if isinstance(truth, list) and not hasattr(exp, "NUM_PHASES"):  # a series, saved as a file
        return truth
    return {exp.PRED_KEY: truth}


def wrong(task, answer):
    if isinstance(answer, list):
        return [1e9] * len(answer)
    (name, value), *more = answer.items()
    if task in LABELS:
        return {**answer, name: next(x for x in LABELS[task] if x != value)}
    if isinstance(value, bool):
        return {name: not value}
    if isinstance(value, dict):  # a pairing
        return {name: dict(zip(value, reversed(value.values())))}
    if isinstance(value, list) and isinstance(value[0], str):  # a ranking
        return {name: value[::-1]}
    return {k: [1e9] * len(v) if isinstance(v, list) else 1e9 for k, v in answer.items()}


def main(set_name):
    questions = {}
    for about in json.loads(Path("/about.json").read_text()):
        dataset, task, template = about["dataset"], about["task"], about["template"]
        files = sorted(Path(f"/data/{dataset}/{task}").glob("*.pkl"), key=lambda f: int(f.stem))
        for f in files[:1] if set_name == "small" else files:
            exp, name = replay.experiment(dataset, task), f"{template}-{int(f.stem):02}"
            entry, agent = replay.run(exp, pickle.loads(f.read_bytes()))
            to, inputs = OUT / name, agent.work / "input"
            for folder in ("environment", "tests", "solution/right", "solution/wrong", "solution/broken"):
                (to / folder).mkdir(parents=True)
            if inputs.is_dir():
                (to / "environment/input").mkdir()
                for x in inputs.iterdir():
                    (to / "environment/input" / x.name).write_bytes(x.read_bytes())
            exp.cleanup(query_id=agent.work.name)
            (to / "tests/key.json").write_text(json.dumps({"dataset": dataset, "task": task, "GT": entry["GT"]}))
            answer = right(task, exp, entry["GT"])
            for kind, text in (("right", json.dumps(answer)), ("wrong", json.dumps(wrong(task, answer))), ("broken", "not json")):
                path = to / "solution" / kind / ("output/solution.json" if isinstance(answer, list) else "answer.txt")
                path.parent.mkdir(exist_ok=True)
                path.write_text(text)
            questions[name] = {"template": template, "case": f"{int(f.stem):02}", "values": {"question": agent.question.strip()}}
        print(f"hearts: {template}", flush=True)
    (OUT / "cases.json").write_text(json.dumps(questions))


if __name__ == "__main__":
    main(sys.argv[1])
