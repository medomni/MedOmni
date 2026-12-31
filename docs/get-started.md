# Get started

From install to a scored run in two commands, with no licence, no key and no Docker. Then your own agent, then real data. To use only the encoders, see [Use the encoders](guides/use-the-encoders.md).

## 1. Install

Python 3.11 or later. To run your own agent in step 4, use Python 3.12 or later.

```bash
pip install medomni
```

```bash
medomni --version
```

If the shell says `medomni: not found`, pip put the command in `~/.local/bin`: open a new shell, or add that folder to your `PATH`.

## 2. First run

```bash
medomni bench run --agent stand-in --set medomni-bench/first-run
```

This one command:

- writes your workspace, `~/.medomni` (or the folder in `MEDOMNI_HOME`), where MedOmni keeps your configuration, built tasks, runs and results. Nothing in it is uploaded;
- writes dummy data for the set's two datasets. It is generated from the dataset packages and contains no patient values;
- builds the set's three tasks, 20 patients each, on the `no-perception` arm, which needs no encoders;
- runs the `stand-in` agent on them. It calls no model: it answers 0.5 for every target.

It takes about 20 seconds.

## 3. Score

```bash
medomni bench score --set medomni-bench/first-run
```

It prints one row per task, target, agent and arm: the score, the number of patients and how many runs failed. The metric is AUC, and every score here is 0.5, the value of a guess, because the stand-in agent gives the same answer for every patient. Each row is labelled "dummy test": scores on dummy data only show that the set runs and scores.

To see what was built, open one task's `instruction.md` under `~/.medomni/tasks/atomtasks/no-perception/`: it is what the agent is given. Each run has its own folder under `~/.medomni/runs/`. Running the set again makes a new run, with its own rows in the score table.

## 4. Run your own agent

Your agent needs a model (a local model server, or an API key for a model provider), Docker, where each task runs, and Harbor, which runs the agent (`pip install harbor`, on Python 3.12 or later).

Write an agent config and set your model in it. See [Test your agent](guides/test-your-agent.md) for every field.

```bash
medomni bench agent new my-agent
```

For a provider's API, export its key in the same shell first, such as `export OPENAI_API_KEY=...`.

```bash
medomni bench run --agent my-agent.yaml --set medomni-bench/first-run
```

`medomni bench run` runs every atom task in Harbor and records each run in its run folder. Score it as in step 3.

## 5. Run on real data

MedOmni hosts no dataset. Download and connect each dataset as in [Connect your data](guides/connect-your-data.md), then build its task set as in [Rebuild a task set](guides/rebuild-a-task-set.md):

- **VitalDB** is open and needs no access request: `medomni-bench/vitaldb-v2`.
- **MIMIC-IV, AI-READI and BDSP** need your own access: `medomni-bench/v1`.

Connecting your copy of a dataset replaces the dummy data the first run connected.

The other arms give the agent encoders, which run as images on your machine. See [Use the encoders](guides/use-the-encoders.md).

## Work on MedOmni itself

To change MedOmni, clone it and install the clone instead. See [Developer roadmap](project/roadmap.md).

```bash
git clone https://github.com/medomni/MedOmni medomni && cd medomni && uv sync
```

## Where next

- [Test your agent](guides/test-your-agent.md): your own model, with and without encoders.
- [Concepts](learn/concepts.md): the terms used above.
