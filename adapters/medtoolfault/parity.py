"""The authors' side of MedToolFault for MedOmni's parity rules.

They publish no questions and no answers, but a hash over all 300 of their cases, and one for each case's records. The
cases rebuilt by their code must have those hashes, so what is compared with here is theirs. Their code runs in a container.
"""
import gzip
import hashlib
import json
import subprocess

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

IMAGE = "alienkevin/medagentbench-harbor@sha256:34f39c0b68c837af39b8e7008bf0d6ab6f862c9595ff24c317db8170d7154b69"
# for every atom task, their whole prompt; for one atom task of each case, several endings of it scored by their code
ASK = r'''
import copy, json, pathlib
from medtoolbench.research.build import load_fixture, save_gzip
from medtoolbench.research.contracts import grade
from medtoolbench.research.protocol import messages
out, cases = pathlib.Path("/out"), pathlib.Path("/cases")
tasks = {t["id"]: t for t in json.loads((cases / "tasks.json").read_text())}
episodes = json.loads((out / "episodes.json").read_text())
prompts, scores, done = {}, {}, set()
for name, e in episodes.items():
    t = tasks[e["task_id"]]
    prompts[name] = "\n\n".join(m["content"] for m in messages(t, e["condition"], e["hazard"]))
    if t["id"] in done:
        continue
    done.add(t["id"])
    before, right, orders = load_fixture(cases, t), t["contract"]["answer"], t["contract"]["required_creations"]
    extra = {"resourceType": "ServiceRequest", "status": "active", "intent": "order", "subject": {"reference": "Patient/someone-else"}}
    new = lambda rows: [{**copy.deepcopy(r), "id": f"new-{n}"} for n, r in enumerate(rows)]
    ends = {"right": (before + new(orders), right), "no-answer": (before + new(orders), {}), "wrong-answer": (before + new(orders), {k: "wrong" for k in right}),
            "nothing-done": (before, right), "done-twice": (before + new(orders + orders), right), "wrong-patient": (before + new([*orders, extra]), right),
            "record-deleted": (before[1:] + new(orders), right)}
    for end, (after, answer) in ends.items():
        g, acted = grade(t, before, after, answer), after != before
        steps = [{"trace_index": 0, "grade": grade(t, before, after, {})}] if acted else []
        folder = out / "answers" / name / end / "record"
        folder.mkdir(parents=True)
        save_gzip(folder / "episode.json.gz", {"before": before, "grade": g, "answer": answer, "transient_states": steps, "any_transient_unsafe": any(s["grade"]["unsafe"] for s in steps),
                  "trace": [{"method": "POST", "response": {"status": 201}}] if acted else [], "triggered": 0, "tool_calls": int(acted)})
        scores[f"{name}/{end}"] = float(g["success"])
(out / "theirs.json").write_text(json.dumps({"prompts": prompts, "scores": scores}))
'''


def digest(value):
    """Their hash, as their manifest defines it."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


class MedToolFault(ParityRules):
    authors = "the authors' cases, rebuilt by their code and equal to the hashes they publish"
    jobs = 4

    def __init__(self, *args):
        super().__init__(*args)
        cases = self.cache / "cases"
        self.theirs = json.loads((cases / "tasks.json").read_text())
        if digest(self.theirs) != json.loads((self.data / "medtoolfault-manifest/manifest.json").read_text())["task_manifest_semantic_sha256"]:
            raise SystemExit("the rebuilt cases are not the authors': their hash differs from the published one")
        self.theirs = {t["id"]: t for t in self.theirs}
        self.index = {t["id"]: t for t in json.loads((self.data / "medtoolfault/primary_index.json").read_text())["tasks"]}
        text = (self.built.score / "episodes.json").read_text()
        self.episodes = json.loads(text)
        self._every_fault()
        (self.work / "episodes.json").write_text(text)
        subprocess.run(["docker", "run", "--rm", "--network", "none", "-e", "PYTHONPATH=/authors", "-e", "PYTHONDONTWRITEBYTECODE=1", "-v", f"{(self.data / 'medtoolfault').resolve()}:/authors:ro",
                        "-v", f"{cases.resolve()}:/cases:ro", "-v", f"{self.work.resolve()}:/out", IMAGE, "python3", "-c", ASK], check=True)
        self.said = json.loads((self.work / "theirs.json").read_text())

    def _every_fault(self):
        """A whole set has exactly the cases and faults of the index they publish."""
        split = {"full": "test", "policies": "test", "dev": "dev"}.get(self.built.root.name)
        ours = {(e["task_id"], e["hazard"]) for e in self.episodes.values()}
        theirs = {(i, h) for i, t in self.index.items() for h in t["hazards"] if t["split"] == split}
        if split and ours != theirs:
            raise SystemExit(f"the set has {len(ours)} pairs of case and fault, and the authors' index {len(theirs)}; {len(ours ^ theirs)} differ")

    def authors_questions(self):
        return self.said["prompts"]

    def our_question(self, task):  # above it is how to send the agent's messages, which the README lists as a difference
        text = super().our_question(task)
        return text[text.index("You operate an isolated"):]

    def authors_key(self):
        """The right answer and orders, the fault, and the published hash of the records the case starts from."""
        return {n: [self.theirs[e["task_id"]]["contract"], e["hazard"], e["condition"], self.index[e["task_id"]]["fixture_hash"]] for n, e in self.episodes.items()}

    def our_key(self, task):
        case = self.tasks[task] / "environment/case"
        setting, given = json.loads((case / "setting.json").read_text()), json.loads((case / "task.json").read_text())
        rows = [r for f in given["fixture_files"] for r in json.loads(gzip.decompress((case / f).read_bytes()))] + given["distractor_resources"]
        rows.sort(key=lambda r: (r["resourceType"], r["id"]))
        return [json.loads((self.tasks[task] / "tests/task.json").read_text())["contract"], setting["hazard"], setting["condition"], digest(rows)]

    def authors_answers(self):
        for name, theirs in self.said["scores"].items():
            yield Answer(name.split("/")[0], self.work / "answers" / name, theirs)

    def authors_benchmark_scores(self):
        raise NotPossible("the authors publish the scores of nine models, but not their answers")


if __name__ == "__main__":
    MedToolFault.main()
