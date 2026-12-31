"""In the image of the task's tests: six answers to one question, each to the authors' code and to our test.sh. Prints only task scores."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

authors = Path("/tmp/authors")
shutil.copytree("/adapter/upstream/benchmark", authors)
truth = next(Path("/tests/benchmark/ground_truth").iterdir())
shutil.copy(truth, authors / "ground_truth" / truth.name)
sys.path.insert(0, str(authors))
from lib.compare import scored_value_columns  # noqa: E402
from lib.db import load_task_config, resolve_task_dir  # noqa: E402

task = Path("/tests/task-name").read_text().strip()
rules = load_task_config(resolve_task_dir(task))["evaluation"]
keys, scored = rules["key_columns"], list(scored_value_columns(rules))
right, rng = pd.read_csv(truth, low_memory=False), np.random.default_rng(0)
numbers = [c for c in scored if pd.api.types.is_numeric_dtype(right[c])]
partly, some = right.copy(), rng.random(len(right)) < 0.1
for c in numbers:
    partly[c] = partly[c].astype("float64")
    partly.loc[some, c] = partly.loc[some, c].fillna(0) + 7
answers = [right, partly, right.sample(frac=0.5, random_state=0), right.assign(**{c: 0 for c in scored}), right.drop(columns=keys[:1]), None]
Path("/workspace").mkdir(exist_ok=True)
logs = Path("/logs/verifier")
logs.mkdir(parents=True, exist_ok=True)
out, reward = Path("/workspace/output.csv"), logs / "reward.txt"
THEIRS = "import json, sys; sys.path.insert(0, sys.argv[1]); from evaluate import evaluate; print('@' + json.dumps(evaluate(*sys.argv[2:])['reward']))"
for answer in answers:
    if answer is None:
        out.write_bytes(b"\x00\xffnot a table")
    else:
        answer.to_csv(out, index=False)
    reward.unlink(missing_ok=True)
    subprocess.run(["bash", "/tests/test.sh"], capture_output=True)
    said = subprocess.run([sys.executable, "-c", THEIRS, str(authors), task, str(out)], capture_output=True, text=True, cwd=authors).stdout
    theirs = json.loads([x for x in said.splitlines() if x.startswith("@")][-1][1:])
    print(json.dumps([float(reward.read_text()) if reward.is_file() else None, theirs]), flush=True)
