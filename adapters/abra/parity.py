"""The authors' side of ABRA for MedOmni's parity rules: their generator, prompt and scoring code, run again from their repository."""
import json
import math
import random
import subprocess
import tempfile
from pathlib import Path

import authors
from names import KINDS, case_of, kind
from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

OPENING = "You are a radiology AI agent operating"
TOOLS = "\n\nThe tools, as JSON:\n"
CLOSED = "the authors publish only tables of average scores: no run, no answers, and no score for a single task"


def spread(task, seed):
    """Three made episodes for a task: near right, half right and far off. They test the scoring code, not a viewer."""
    key, rng = task["expected_outcome"], random.Random(seed)
    uid = {"study_uid": task["study_uid"]}
    state = {"sliceIndex": 0, "windowWidth": 400, "windowCenter": 40, "zoom": 1, "seriesInstanceUID": task.get("initial_series_uid")}
    for far in (0, 1, 2):
        calls, end = [("get_study_series", uid), ("set_viewport_slice", {"slice_index": rng.randrange(60)})], dict(state)
        if task["task_type"] == "viewer_control":
            end |= {"sliceIndex": key.get("slice_index", 0) + (far == 2), "windowWidth": key.get("window_width", 0) + 5 * (far > 0),
                    "windowCenter": key.get("window_center", 0)}
        elif "answer" in key:
            calls.append(("submit_answer", {"answer": [key["answer"], f" {key['answer']} slices", "E"][far]}))
        elif "laterality" in key:
            calls.append(("submit_birads_report", {"laterality": key["laterality"] if far < 2 else "bilateral", "lesion_count": key["lesion_count"] + far,
                          "birads_category": key["birads_category"] - far, "enhancement_present": far < 2, "findings": [{"location_quadrant": "UOQ"}]}))
        elif "finding_type" in key:
            for lesion in key.get("reference_lesions") or [key]:
                at = lesion["reference_point"]
                calls.append(("submit_longitudinal_finding", {"finding_type": "new_lesion", "slice_index": lesion["slice_index"] + far,
                              "location": {"x": at["x"] + far * rng.uniform(5, 25), "y": at["y"] - far * rng.uniform(0, 15)}}))
            calls.append(("submit_longitudinal_complete", {}))
        else:
            found = key.get("reference_findings") or [{"label": "Nodule", "reference_polygons": key.get("reference_polygons") or
                                                       {key["slice_index"]: key["reference_polygon"]}}]
            for f in found:
                for s, points in f["reference_polygons"].items():
                    x, y = (sum(p[i] for p in points) / len(points) for i in (0, 1))
                    r = max(math.dist(p, (x, y)) for p in points) * rng.uniform(0.6, 1.1)
                    name, shape = [("add_polygon_segmentation", {"points": [[p[0] + far, p[1]] for p in points]}),
                                   ("add_circle_segmentation", {"center": [x + far, y], "radius": r}),
                                   ("add_rectangle_segmentation", {"top_left": [x - r, y - r], "bottom_right": [x + r, y + r]})][far]
                    calls.append((name, {"label": f["label"], "slice_index": int(s) + (far == 2), **shape}))
        yield [{"turn": n, "tool_name": t, "arguments": x, "result": {}, "success": not (far == 2 and n == 2), "error": None}
               for n, (t, x) in enumerate(calls, 1)], end


class ABRA(ParityRules):
    authors = "the authors' own code at the pinned commit: task generator, prompt builder and scorers"
    jobs = 4

    def __init__(self, *args):
        super().__init__(*args)
        made, _ = authors.tasks(self.data)
        named = {f"{KINDS[kind(t)]}-{case_of(t)}": t for t in made}
        self.ids = {t: named[t] for t in self.tasks}
        self.made = {i: made[i] for i in self.ids.values()}
        self.episodes = [(i, *e) for n, (i, t) in enumerate(self.made.items()) for e in spread(t, n)]
        with tempfile.TemporaryDirectory() as tmp:
            self.said = json.loads(authors.python(["/generate/score.py"], {authors.unpack(self.data, tmp): "/repo:ro", authors.HERE / "generate": "/generate:ro"},
                                                  input=json.dumps({"tasks": self.made, "episodes": self.episodes}), text=True, stdout=subprocess.PIPE).stdout)

    def authors_questions(self):
        return {t: self.said["questions"][i] for t, i in self.ids.items()}

    def explain(self, task, ours, theirs):
        start, end = ours.find(OPENING), ours.find(TOOLS)
        if 0 < start < end and ours[start:end].strip() == theirs.strip():
            return "ours opens with how to use the viewer from a shell and ends with the tools; the authors' prompt between them is the same"
        return ""

    def authors_key(self):
        return {t: json.loads(json.dumps(self.made[i])) for t, i in self.ids.items()}

    def our_key(self, task):
        return json.loads((self.tasks[task] / "tests/task.json").read_text())

    def authors_answers(self):
        tasks = {i: t for t, i in self.ids.items()}
        for n, ((i, calls, state), score) in enumerate(zip(self.episodes, self.said["scores"])):
            record = Path(self.work) / f"episode{n}" / "record"
            record.mkdir(parents=True)
            (record / "trajectory.json").write_text(json.dumps(calls))
            (record / "final_state.json").write_text(json.dumps(state))
            yield Answer(tasks[i], record.parent, score)

    def authors_benchmark_scores(self):
        raise NotPossible(CLOSED)


if __name__ == "__main__":
    ABRA.main()
