# Get started

Install MedOmni, run a first benchmark on dummy data and score it. You need no licence, no key and no Docker. After that, bring your own agent and your own data.

## 1. Install

You need Python 3.11 or later, or 3.12 or later to run your own agent (step 5).

```bash
pip install medomni
```

```bash
medomni --version
```

If the shell says `medomni: not found`, pip put the command in `~/.local/bin`. Open a new shell, or add that folder to your `PATH`.

## 2. Run

```bash
medomni bench run --agent stand-in --set medomni-bench/first-run
```

In about 20 seconds, this command:

- **generates dummy data** for two datasets. The values are invented, and no patient is in them.
- **constructs the tasks:** three questions, each asked about 20 dummy patients.
- **runs an agent** on them. The `stand-in` agent calls no model and answers 0.5 every time.

Everything is written to your workspace, `~/.medomni`, or the folder in `MEDOMNI_HOME`. Nothing in it is uploaded.

## 3. Score

```bash
medomni bench score --set medomni-bench/first-run
```

```text
task                              target                agent     arm            run              metric  score  patients  failed  data
aireadi_depression-lifestyle@n20  cesd10_ge_10          stand-in  no-perception  20270101-074305  auc     0.500  20        0/20    dummy test
bdsp_depression-sleep@n20         depressive_disorders  stand-in  no-perception  20270101-074305  auc     0.500  20        0/20    dummy test
bdsp_hf-sleep@n20                 heart_failure         stand-in  no-perception  20270101-074305  auc     0.500  20        0/20    dummy test
```

- **The score is 0.5**, the AUC of a guess, because the agent gives every patient the same answer.
- **"dummy test"** marks every score on dummy data. It shows that the benchmark runs, and nothing about the agent.
- **What the agent was given** is in each task's `instruction.md`, under `~/.medomni/tasks/atomtasks/no-perception/`.

## 4. Try a dummy MIMIC-IV

MIMIC-IV needs a licence. A dummy copy does not, so you can try MedOmni-Bench's nine MIMIC-IV questions first:

```bash
medomni bench run --agent stand-in --set medomni-bench/mimic-iv-dummy
```

```bash
medomni bench score --set medomni-bench/mimic-iv-dummy
```

## 5. Run your own agent

You need:

- **a model:** a local model server, or an API key from a provider
- **Docker**, running. Each task runs in a container.
- **[Harbor](https://github.com/harbor-framework/harbor)**, which runs the agent: `pip install harbor`

Write an agent config, then set your model in `my-agent.yaml`. [Test your agent](guides/test-your-agent.md) explains every field.

```bash
medomni bench agent new my-agent
```

For a provider's API, export its key in the same shell, such as `export OPENAI_API_KEY=...`. Then run the agent, and score it as in step 3:

```bash
medomni bench run --agent my-agent.yaml --set medomni-bench/first-run
```

This runs your agent 60 times, once per question and patient. A provider charges for each run.

## 6. Use real data

MedOmni hosts no data. You download each dataset from its owner.

| Dataset | Access | Task set |
|---|---|---|
| VitalDB | Open to everyone | `medomni-bench/vitaldb-v2` |
| MIMIC-IV, AI-READI and BDSP | Your own licence for each | `medomni-bench/v1` |

1. [Connect your data](guides/connect-your-data.md). Your copy then takes the place of the dummy one.
2. [Rebuild a task set](guides/rebuild-a-task-set.md) from it.
3. Run and score your agent as above.

Each dataset's licence decides which models may read it. MedOmni refuses a model route that the licence does not allow; see [Datasets](reference/datasets.md#available-datasets).

## Where next

- [Test your agent](guides/test-your-agent.md): your own model, with and without encoders.
- [Use the encoders](guides/use-the-encoders.md): tools that read ECGs and images. They also work on their own.
- [Concepts](learn/concepts.md): the terms used above.
- [Developer roadmap](project/roadmap.md): to change MedOmni itself, clone it and install the clone:

    ```bash
    git clone https://github.com/medomni/MedOmni medomni && cd medomni && uv sync
    ```
