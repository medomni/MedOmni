# Test your agent

Run your own agent on a benchmark and read its score. You choose the tasks, and the conditions the agent works under.

## Before you start

- [Get started](../get-started.md) works on your machine.
- Docker is running, and Harbor is installed: `pip install harbor`, on Python 3.12 or later. Harbor runs the agent on each task in a container.
- You have a model: a local model server, or an API key from a provider.

## 1. Pick a task set

**MedOmni-Bench**, our own benchmark:

| Task set | Data | Arms |
|---|---|---|
| `medomni-bench/first-run` | Dummy data: three questions. No licence | `no-perception` |
| `medomni-bench/mimic-iv-dummy` | Dummy MIMIC-IV: nine questions. No licence | `no-perception` |
| `medomni-bench/vitaldb-v2` | VitalDB, which is open | `encoders`, `no-perception` |
| `medomni-bench/v1` | MIMIC-IV, AI-READI and BDSP. Your own licence for each | `encoders`, `no-perception` |
| `medomni-bench/modality-ladder` | The same three, with their ladder cohorts | `modality-ladder` |

The two dummy sets build themselves. Build the others first, as in [Rebuild a task set](rebuild-a-task-set.md).

**The other benchmarks in the Hub**, such as `medagentsbench/small`. Each folder in [`benchmarks/`](https://github.com/medomni/MedOmni/tree/main/benchmarks) has a README with its task sets and the data they need. Build one with:

```bash
medomni bench build --set medagentsbench/small
```

## 2. Pick the conditions

An *arm* is one way of giving the agent the same tasks. MedOmni-Bench has four:

| Arm | The agent gets |
|---|---|
| `encoders` | The patient's evidence, and the encoders for the families it holds |
| `no-perception` | The same evidence, with no encoders |
| `encoders-required` | The evidence and the encoders, and it must call at least one |
| `modality-ladder` | Six rungs, each with more input families than the last |

Every score names its arm. Compare one agent across arms, or several agents under one arm. [Runs](../learn/bench/runs.md#arms) explains arms.

## 3. Describe your agent

```bash
medomni bench agent new my-agent
```

This writes `my-agent.yaml` for you to fill in:

```yaml
kind: agent
name: my-agent
model: openai/my-model
route: cloud
settings:
  scaffold: terminus-2
  model_served: my-model-2026-10-01
  env:
    OPENAI_API_KEY: ${OPENAI_API_KEY}
  max_turns: 300
```

| Field | Meaning |
|---|---|
| `kind` | Always `agent`. |
| `name` | The agent's name, as the scores show it. |
| `model` | The model to request. |
| `route` | `local` for a model on your machine, `cloud` for a provider's API. |
| `runner` | Optional: another runner than the usual one. MedOmni's tests use `runner: replay`. |
| `settings.scaffold` | The Harbor agent that drives the model. |
| `settings.model_served` | The model name that the provider reports back. If it reports another name, the run is an error and is never scored. |
| `settings.env` | Your keys, only as `${VARNAME}`. Never write a key itself into this file: on a `cloud` route the run is refused. |
| `settings.max_turns` | The most turns the agent may take on one task. |
| `settings.api_base` | The address of a model server on your machine, or of a compatible API. |

**The licence decides the route.** MedOmni refuses a run on a route that a dataset's licence denies. Where the licence sets conditions, it prints them, and you must meet them. See [Datasets](../reference/datasets.md#available-datasets).

## 4. Run

Export your key in the same shell:

```bash
export OPENAI_API_KEY=...
```

```bash
medomni bench run --agent my-agent.yaml --set medomni-bench/v1 --arm encoders --arm no-perception
```

- **Arms:** without `--arm`, every arm of the set runs.
- **Cost:** the agent runs once per task and arm, and a provider charges for each. Start with a small set.
- **Checks:** the tasks are checked first, and nothing runs if a check fails. See [Runs](../learn/bench/runs.md#what-a-run-checks).
- **Progress:** one line counts the finished and failed tasks. For a live view of a MedOmni-Bench run, use `medomni studio progress <run>` in another shell, with the run name that is printed first.
- **If some tasks fail on our side,** such as a container that did not start: the other Hub benchmarks can run only those again, with `medomni bench resume --run <run>`. For MedOmni-Bench, run the set again.

## 5. Score

```bash
medomni bench score --set medomni-bench/v1 --agent my-agent
```

It prints one row per score and saves the table in your workspace.

- **MedOmni-Bench** gives each target its metric, its score, the patients, and how many runs failed.
- **The other benchmarks** use their authors' own measure.
- **A missing or malformed answer** is the agent's failure and counts as one. A failure on our side gives no score, so it never looks like a bad agent.

[Scoring](../learn/bench/scoring.md#refusals-and-failures) lists when a score is refused.

!!! warning "Results are patient data"
    With licensed data, the run folders and the results name patients. They fall under each dataset's agreement, so keep them in your workspace.

## The results file

You need this only to go beyond the printed table of MedOmni-Bench. Runs are lines of `runs.jsonl` in each [run folder](../learn/bench/runs.md#run-folders). Scores are lines of `results.jsonl` in your workspace. Cost and encoder use are in them too.

Contract: result record, `src/medomni/pipeline/contracts/schemas/result-record.schema.json`.

| Record | One per | Key fields |
|---|---|---|
| Run (`kind: run`) | agent run on one atom task | `run_id`, `task_set` (`<benchmark>/<set>`), `task` (`<template>@<cohort>`), `task_version` (`N.X`), `intelligence` (`kind: agent` and its name), `config_hash`, `model_served`, `error_kind`, `api_cost`, `data` (`dummy` on generated data); in its `agent` block: `arm`, `arm_variant` (the ladder's rung, `r1` to `r6`), `encoders_served`, `encoder_calls`, `files_opened` |
| Score (`kind: score`) | task × target × agent × arm × repetition | `run_id`, `task_set`, `task_set_hash`, `target`, `config_hash`, `task_version`, `intelligence`, `arm` and `arm_variant` when the runs had them, `n_atoms`, `n_failed`, `metric`, `value`, `flags`, `encoder_use`, `data` (`dummy` on generated data) |

[Scoring](../learn/bench/scoring.md#results-file) explains how it is written.

## Where next

- [Use the encoders](use-the-encoders.md): what the `encoders` arm gives your agent.
- [Write a benchmark](write-a-benchmark.md): your own questions, on your own data.
