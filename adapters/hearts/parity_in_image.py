"""The authors' side of parity, in a container with no network and no model: parity_in_image.py <set>.

Their runner, unchanged, goes over their released cases with a scripted agent, once for each run in RUNS. Their code then
scores what it kept, and makes the table their leaderboard reads. What the agent saw and answered is written down.
"""
import asyncio
import contextlib
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path
from unittest.mock import MagicMock

for name in ("typer", "dotenv", "yaml", "matplotlib", "matplotlib.pyplot", "seaborn", "IPython", "IPython.display", "utils.agent", "utils.save_log", "utils.str"):
    sys.modules[name] = MagicMock()  # what their files import for the command line, models and plots
sys.path.insert(0, "/tests")
import replay  # noqa: E402
from in_image import right, wrong  # noqa: E402

import run_exp_freeze  # noqa: E402
from utils import exp as runner, result_analysis  # noqa: E402
from utils.experiment_tags import TaskCategory  # noqa: E402

OUT, RUNS = Path("/out"), ("claude_haiku", "deepseek", "qwen")  # names their leaderboard knows; no such model was called
cases, table = {}, {}


def scripted(n, task, answer):
    """What the agent writes for case n: right, near, wrong, oddly written, unreadable or nothing."""
    kind, series = n % 10, isinstance(answer, list)

    def near(x):
        return [near(v) for v in x] if isinstance(x, list) else x * 1.07 + n % 5 if isinstance(x, (int, float)) and not isinstance(x, bool) else x

    if kind in (3, 4):
        values = answer if series else list(answer.values())
        number = isinstance(values[0], float) or isinstance(values[0], list) and isinstance(values[0][0], float) or task == "meal_time_localization"
        if not number or kind == 4 and n % 3 == 0:
            answer = wrong(task, answer)
        else:
            answer = near(answer) if series else {k: near(v) for k, v in answer.items()}
    if kind == 5:
        return "Here is my answer:\n```json\n" + json.dumps(answer) + "\n```"
    if kind == 6:
        return "I could not decide."
    if kind == 7:
        return None
    if kind == 8:
        answer = answer + answer[:1] if series else {k: [v] for k, v in answer.items()}
    if kind == 9:
        answer = answer[1:] if series else {k: round(v) if isinstance(v, float) else str(v) for k, v in answer.items()}
    return json.dumps(answer)


class Agent:
    def __init__(self, run, about, number):
        self.run, self.about, self.number, self.now = run, about, number, None

    async def query(self, prompt, data=None, logs_dir=None, query_id=None):
        task, work = self.about["task"], Path("agent_working") / query_id
        n, truth = self.now["testcase_idx"], json.loads(json.dumps(self.now["GT"], default=int))
        name, exp = f"{self.about['template']}-{n:02}", replay.experiment(self.about["dataset"], task)
        inputs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(work.glob("input/*"))}
        cases[name] = {"question": prompt, "inputs": inputs, "truth": truth}
        answer = right(task, exp, truth)
        said = scripted(n + self.number, task, answer)
        folder = OUT / "answers" / self.run / name / "workspace"
        folder.mkdir(parents=True)
        if said is None:
            return ""
        if isinstance(answer, list):
            (folder / "output").mkdir()
            for to in (work, folder):
                (to / "output/solution.json").write_text(said)
            return "I copied the trend."
        (folder / "answer.txt").write_text(said)
        return said


async def no_wait(seconds):
    pass


def main(set_name):
    runner.asyncio.sleep = no_wait
    abouts, scores = json.loads(Path("/about.json").read_text()), {}
    for r, run in enumerate(RUNS):
        results = Path(f"/tmp/results/{run}")
        results.mkdir(parents=True)
        for t, about in enumerate(abouts):
            dataset, task = about["dataset"], about["task"]
            agent = Agent(run, about, t * 3 + r * 4)
            replay.experiment(dataset, task)  # lets the CGMacros tasks start, see replay.py
            config = runner.Config(dataset, runner.TaskConfig(task), 1 if set_name == "small" else 50, run, runner.AgentConfig(), "/data", str(results), "/tmp/logs")
            exp = runner.get_experiment_class(dataset, task, config.num_test, agent, logs_dir=config.logs_dir)

            def watched():
                for data in run_exp_freeze.fix_data_iterator(config):
                    agent.now = data
                    yield data

            kept = results / f"{dataset}_{task}_codeact_0.json"
            asyncio.run(runner.run_concurrent_experiment(exp, watched(), n_jobs=1, result_file_path=str(kept)))
            runner.process_results([], config, exp, result_file_path=str(kept))
            for entry in json.loads(kept.read_text())[:-1]:
                scores[f"{run}/{about['template']}-{entry['testcase_idx']:02}"] = replay.alone(exp, entry)[1] or 0.0
        for row in result_analysis.assemble_results_df(str(results)).to_dict("records"):
            found = [row[m] for m in ("Accuracy", "SMAPE") if isinstance(row.get(m), float) and math.isfinite(row[m])]
            line = table.setdefault((row["dataset"], row["task"]), {"dataset": row["dataset"], "task": row["task"], "interm_cat": str(
                result_analysis.get_specific_tag_values(row["dataset"], row["task"], TaskCategory))})
            line[run] = found[0] if found else ""
    (OUT / "authors.json").write_text(json.dumps({"cases": cases, "scores": scores}))
    with open(OUT / "merged_metric_results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, ["dataset", "task", *RUNS, "interm_cat"])
        writer.writeheader()
        writer.writerows(table.values())


if __name__ == "__main__":
    with contextlib.redirect_stdout(io.StringIO()):  # their runner prints as it goes
        main(sys.argv[1])
