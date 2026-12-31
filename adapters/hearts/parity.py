"""The authors' side of HEARTS for MedOmni's parity rules: their own runner and leaderboard over their released cases, with
scripted answers, since they publish no model's answers."""
import hashlib
import json
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, ParityRules
from medomni.pipeline.evaluate.protocol.spec import Result, RunFolder, write_lines

HERE = Path(__file__).resolve().parent
NODE = "node:22-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070"


class Hearts(ParityRules):
    authors = "the authors' runner over their released cases, with scripted answers in place of a model"
    jobs = 4

    def __init__(self, *args):
        super().__init__(*args)
        code, board, out = (self.work / x for x in ("code", "board", "out"))
        for source in ("hearts-code", "hearts-runner"):
            shutil.copytree((self.data / source).resolve(), code, dirs_exist_ok=True)
        board.mkdir()
        out.mkdir()
        for name in ("js/leaderboard-data.js", "js/models.js"):
            shutil.copyfile(code / name, board / Path(name).name)
        shutil.copyfile(code / "vendor/papaparse.min.js", board / "papaparse.cjs")
        shutil.copyfile(HERE / "parity_board.mjs", board / "board.mjs")
        (board / "package.json").write_text('{"type": "module"}')
        about = [{"template": p.parent.name, **tomllib.loads(p.read_text())} for p in sorted((HERE / "templates").glob("*/about.toml"))]
        (self.work / "about.json").write_text(json.dumps(about))
        tests = self.work / "tests"
        (tests / "authors").mkdir(parents=True)
        for f in (HERE / "templates/common/tests/replay.py", HERE / "in_image.py"):
            shutil.copyfile(f, tests / f.name)
        mounts = {tests: "/tests", code: "/tests/authors", HERE / "vctk": "/vctk", HERE / "parity_in_image.py": "/parity.py", self.work / "about.json": "/about.json",
                  **{(self.data / f"hearts-{d}").resolve(): f"/data/{d}" for d in {x["dataset"] for x in about}}}
        first = next(iter(self.tasks))
        image = list(self.images([first]).values())[0]
        subprocess.run(["docker", "run", "--rm", "--network", "none", *(x for k, v in mounts.items() for x in ("-v", f"{k}:{v}:ro")), "-v", f"{out}:/out",
                        "-e", "VCTK_DATA_DIR=/vctk", "-w", "/tmp", image, "python", "-I", "-B", "-W", "ignore", "/parity.py", "full" if len(self.tasks) > 30 else "small"], check=True)
        self.out, self.theirs = out, json.loads((out / "authors.json").read_text())

    @staticmethod
    def with_files(question, hashes):
        """A question is also the signals that come with it, so each file counts as a line of it."""
        return "\n".join([question.strip(), *(f"{name} {digest}" for name, digest in sorted(hashes.items()))])

    def authors_questions(self):
        return {t: self.with_files(x["question"], x["inputs"]) for t, x in self.theirs["cases"].items()}

    def our_question(self, task):  # above it is where to work and where to answer, which the README lists as a difference
        files = (self.tasks[task] / "environment").glob("input/*")
        return self.with_files(super().our_question(task).split("\nTask:\n", 1)[1], {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in files})

    def authors_key(self):
        return {t: x["truth"] for t, x in self.theirs["cases"].items()}

    def our_key(self, task):
        return json.loads((self.tasks[task] / "tests/key.json").read_text())["GT"]

    def authors_answers(self):
        for name, score in self.theirs["scores"].items():
            run, task = name.split("/")
            if task in self.tasks:
                yield Answer(task, self.out / "answers" / run / task, score, run)

    def authors_benchmark_scores(self):
        found = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{self.work / 'board'}:/board:ro", "-v", f"{self.out}:/out:ro", NODE,
                                "node", "/board/board.mjs", "/out/merged_metric_results.csv"], check=True, capture_output=True, text=True).stdout
        return {run: round(value, 6) for run, value in json.loads(found).items() if value is not None and (self.out / "answers" / run).is_dir()}

    def benchmark_score(self):
        """The general rule gives score.py our task scores. Ours reads the answers, so they are laid out as Harbor keeps them."""
        published, same = self.authors_benchmark_scores(), 0
        for run, theirs in published.items():
            folder, rewards = RunFolder(Path(tempfile.mkdtemp(dir=self.work))), {a.task: ours for a, ours in self._scored() if a.run == run}
            for task in self.tasks:
                shutil.copytree(self.out / "answers" / run / task, folder.harbor / task / "artifacts")
            write_lines(folder.results, [Result(task=c.task, template=c.template, case=c.case, status="graded", rewards={"reward": rewards[c.task]},
                                                trial=f"harbor/{c.task}") for c in self.cases])
            same += self._official(folder).value == theirs
        return self._count(len(published), same)


if __name__ == "__main__":
    Hearts.main()
