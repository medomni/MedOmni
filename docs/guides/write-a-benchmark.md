# Write a benchmark

Design your own benchmark in MedOmni, from your data to a score. This page builds a small one, with four invented patients and one question, that you can copy and change.

[Benchmark protocol](../learn/core/protocol.md) explains what each file is for. To add a question to MedOmni-Bench instead, see [Add a task](add-a-task.md).

## Before you start

- [Get started](../get-started.md) works on your machine.
- Docker is running, and Harbor is installed: `pip install harbor`, on Python 3.12 or later. Only steps 5 and 6 need them.

## Steps

### 1. Make a private folder

Your benchmark can stay on your machine. Make a folder for it, and name the folder in `~/.medomni/workspace.yaml`:

```yaml
private: /path/to/my-folder
```

MedOmni looks there for `benchmarks/` and `datasets/`, laid out as in its own repository. Every file below goes in this folder, except the data.

### 2. Describe the data

Keep the data itself outside the folder. Here it is one file:

```csv title="my-data/labs.csv"
patient,test,value
P-0001,potassium,4.1
P-0001,potassium,5.3
P-0002,potassium,3.9
P-0003,potassium,4.4
P-0003,sodium,140
P-0004,potassium,3.2
```

Two short files say which release it is and what its licence allows. `ids` is what a patient's id looks like, so that MedOmni can stop one from getting into your benchmark.

```yaml title="datasets/my-data/dataset.yaml"
description: {unit: patient, time: none, version: "1.0"}
```

```yaml title="datasets/my-data/policy.yaml"
dataset: my-data
version: "1.0"
access: credentialed
license: {id: My data licence, url: "https://example.org/licence"}
ids: ['P-\d{4}']
routes: {local: allow, cloud: deny}
publish: {schema: allow, templates: allow, recipes: allow, id_lists: deny, labels: deny, per_record_derived: deny, samples: deny}
use: {commercial: false}
sources: ["https://example.org/licence"]
```

Write the policy from the licence you signed. [Datasets](../reference/datasets.md) lists the fields. Then connect your copy:

```bash
medomni bench data connect my-data --version 1.0 --path /path/to/my-data
```

### 3. Write the question

A question is a [Harbor](https://github.com/harbor-framework/harbor) task folder with `{{blanks}}`. MedOmni fills it once per patient.

```markdown title="benchmarks/my-benchmark/templates/highest/instruction.md"
`/workspace/labs.csv` holds one patient's blood tests.

What is the highest {{test}} value? Write only the number to `/workspace/answer.txt`.
```

```toml title="benchmarks/my-benchmark/templates/highest/task.toml"
schema_version = "1.2"
artifacts = ["/workspace/answer.txt"]

[agent]
timeout_sec = 600.0

[verifier]
environment_mode = "separate"
timeout_sec = 60.0

[verifier.environment]
network_mode = "no-network"

[environment]
network_mode = "no-network"
build_timeout_sec = 600.0
cpus = 1
memory_mb = 1024
```

With licensed data, `no-network` must be in both places. The agent's model is called from outside the container, so it still works.

```dockerfile title="benchmarks/my-benchmark/templates/highest/environment/Dockerfile"
FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends tmux asciinema && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
COPY labs.csv /workspace/labs.csv
STOPSIGNAL SIGKILL
CMD ["sleep", "infinity"]
```

The tests check one answer. They run in a container of their own, which the agent never sees.

```dockerfile title="benchmarks/my-benchmark/templates/highest/tests/Dockerfile"
FROM python:3.11-slim-bookworm
COPY . /tests/
STOPSIGNAL SIGKILL
```

```bash title="benchmarks/my-benchmark/templates/highest/tests/test.sh"
#!/bin/bash
mkdir -p /logs/verifier
python3 /tests/grade.py
```

```python title="benchmarks/my-benchmark/templates/highest/tests/grade.py"
try:
    right = float(open("/tests/answer.txt").read())
    ok = abs(float(open("/workspace/answer.txt").read()) - right) < 0.01
except Exception:  # no answer, or not a number
    ok = False
open("/logs/verifier/reward.txt", "w").write(str(int(ok)))
```

### 4. Write the three files of the recipe

The facts:

```toml title="benchmarks/my-benchmark/benchmark.toml"
protocol = 2
kind = "native"
name = "my-benchmark"
version = "1.0"
title = "My benchmark"
authors = "Our lab"
license = "Apache-2.0"
measure = "accuracy, %"

[sets.full]
about = "the highest potassium of every patient"
tasks = 4

[[data]]
name = "my-data"
version = "1.0"
get = "Ask our lab."
```

The builder. It yields one `Case` per task:

```python title="benchmarks/my-benchmark/builder.py"
import csv
from collections import defaultdict

from medomni.pipeline.construct.templates import Case, TemplateBuilder


class Highest(TemplateBuilder):
    name, version = "my-benchmark", "1"

    def cases(self):
        patients = defaultdict(list)
        with open(self.data / "my-data/labs.csv") as file:
            for row in csv.DictReader(file):
                patients[row["patient"]].append((row["test"], row["value"]))
        for n, patient in enumerate(sorted(patients), 1):
            rows = patients[patient]
            right = max(float(value) for test, value in rows if test == "potassium")
            yield Case(
                "highest", f"case-{n}", {"test": "potassium"},
                shown={"environment/labs.csv": "test,value\n" + "".join(f"{t},{v}\n" for t, v in rows)},
                hidden={"tests/answer.txt": str(right),
                        "solution/solve.sh": f"echo {right} > /workspace/answer.txt\n",
                        "solution/wrong.sh": f"echo {right + 1} > /workspace/answer.txt\n",
                        "solution/broken.sh": "echo unknown > /workspace/answer.txt\n"})
```

- **`shown`** is what the agent may see. **`hidden`** is the answer and the solutions.
- **The name** of a task is your own number. A patient's id there stops the build.
- **Invented cases** go in a set named `made-up`. MedOmni labels its scores "dummy test".
- **The same data must give the same tasks.** Sort what you read, and use no clock and no unseeded random choice.

The score:

```python title="benchmarks/my-benchmark/score.py"
from medomni.core.protocol import Score, Scorer


class Accuracy(Scorer):
    def score(self, results):
        return Score(value=100 * sum(r.reward for r in results) / len(results))
```

### 5. Build and check it

```bash
medomni bench build --set my-benchmark/full
```

```bash
medomni bench check --set my-benchmark/full
```

`check` calls no model. It does two things:

- **The eight rules.** It builds the tasks again, as another lab would, and names every rule that is broken.
- **Four fixed agents.** They give the right answer, no answer, a wrong one and a malformed one. The right one must score best.

### 6. Run an agent

```bash
medomni bench run --agent my-agent.yaml --set my-benchmark/full
```

```bash
medomni bench score --set my-benchmark/full
```

[Test your agent](test-your-agent.md) explains the agent config. This example allows local models only, because its policy says `cloud: deny`.

## Share it

- **Share the folder** `benchmarks/my-benchmark/`, and the two files in `datasets/my-data/`. Never share the data or what was built from it.
- **Compare labs** with `fingerprint.json`, in `~/.medomni/built/my-benchmark/full/`. Two labs with the same fingerprint have the same tasks. It holds only names, versions, counts and hashes.
- **Publish it** in the Hub with a [pull request](../project/pull-requests.md). Add a `README.md` that says how it was tested. If that was on dummy data only, its first lines say so: "**Tested on dummy data only. Not yet run on real data.**"

## When the build stops

The message starts with the rule that was broken.

| Message | What to do |
|---|---|
| `is not connected` | Connect your copy, as in step 2 |
| `No data in the recipe` | A file in the benchmark's folder holds a patient's id. Remove it |
| `"Public" needs proof` | Write the dataset's `policy.yaml` |
| `Closed network` | Add `network_mode = "no-network"` in both places |
| `All tasks` | The builder gave another number of tasks than `benchmark.toml` names |
| `The same tasks` | Something differs from build to build: a date, a random choice, or the order of a set |

## Where next

- [Benchmark protocol](../learn/core/protocol.md): the whole form, and the eight rules.
- [MedAgentBench](https://github.com/medomni/MedOmni/tree/main/benchmarks/medagentbench): a larger example.
