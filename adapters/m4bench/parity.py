"""The authors' side of M4Bench for MedOmni's parity rules. Their published runs show each question and the size of its
answer key, but not the answers, so answers made here go to their scoring code too. Needs the `zstd` command."""
import csv
import gzip
import json
import shutil
import subprocess
import tarfile
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from medomni.pipeline.evaluate.protocol.parity_rules import Answer, NotPossible, ParityRules

HERE = Path(__file__).resolve().parent
IMAGE = "medomni/m4bench-tests:1"


class M4Bench(ParityRules):
    authors = "the authors' 1,960 published runs, and their scoring code on the same answers"
    jobs = 6

    def __init__(self, *args):
        super().__init__(*args)
        self.upstream = {t: (p / "tests/task-name").read_text().strip() for t, p in self.tasks.items()}
        self.asked, self.sizes = defaultdict(set), defaultdict(set)
        if not shutil.which("zstd"):
            return
        for task, plain, question, result in self.published():
            if plain and question:
                self.asked[task].add(question)
            if not result.get("extra_keys") and result.get("agent_unique_keys"):  # every row it gave is in their key
                self.sizes[task.removesuffix("-raw")].add(result["agent_unique_keys"])  # both ways of asking share one key

    def published(self):
        """(task, whether it is the plain question, the question, the evaluator's result) of every run."""
        for archive in sorted((self.data / "m4bench-evidence").glob("*.tar.zst")):
            runs = defaultdict(dict)
            with subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE) as p, tarfile.open(fileobj=p.stdout, mode="r|") as tar:
                for member in tar:
                    folder, _, name = member.name.rpartition("/")
                    if member.isfile() and name in ("instruction.md", "result.json"):
                        runs[folder][name] = tar.extractfile(member).read().decode()
            for r in runs.values():
                if "result.json" in r:
                    d = json.loads(r["result.json"])
                    yield d["task"], d["condition"] == "no-skill" and d["schema"] == "native", r.get("instruction.md", "").strip(), d["test_results"]

    def authors_questions(self):
        found = {t: self.asked[u] for t, u in self.upstream.items() if self.asked[u]}
        if any(len(q) > 1 for q in found.values()):
            raise NotPossible("their published runs ask one question in several wordings")
        return {t: next(iter(q)) for t, q in found.items()}

    def authors_key(self):
        """The number of rows: the largest clean answer of any run."""
        return {t: max(n) for t, u in self.upstream.items() if (n := self.sizes[u.removesuffix("-raw")])}

    def our_key(self, task):
        with gzip.open(next((self.tasks[task] / "tests/benchmark/ground_truth").iterdir()), "rt") as f:
            return sum(1 for _ in csv.reader(f)) - 1

    def our_scores(self):
        """Both sides score side by side in one container: the answers are whole tables, too large to keep."""
        with tempfile.TemporaryDirectory() as tmp:
            lines = (HERE / "templates/common/tests/Dockerfile").read_text().splitlines()
            (Path(tmp) / "Dockerfile").write_text("\n".join(x for x in lines if not x.startswith("COPY")) + "\n")
            subprocess.run(["docker", "build", "-q", "-t", IMAGE, tmp], check=True, stdout=subprocess.DEVNULL)

        def both(task):
            done = subprocess.run(["docker", "run", "--rm", "--network", "none", "-v", f"{(self.tasks[task] / 'tests').resolve()}:/tests:ro",
                                   "-v", f"{HERE}:/adapter:ro", IMAGE, "python", "-B", "/adapter/parity_in_image.py"],
                                  check=True, stdout=subprocess.PIPE, text=True).stdout
            return [(Answer(task, self.work, theirs), ours) for ours, theirs in map(json.loads, done.splitlines())]

        with ThreadPoolExecutor(self.jobs) as pool:
            return [g for found in pool.map(both, self.tasks) for g in found]

    def authors_benchmark_scores(self):
        raise NotPossible("the authors hold back the answers of their runs, because they hold patient data")


if __name__ == "__main__":
    M4Bench.main()
