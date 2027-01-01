# Benchmark protocol

What a benchmark is in MedOmni, and what MedOmni promises about it.

**recipe + licensed data = the complete tasks**

A recipe is everything about a benchmark except the data: its questions, the rules that pick from the data, the code that builds the tasks, and the score.

## A recipe

A recipe is one folder. MedOmni reads three files in it:

```text
benchmarks/<benchmark>/
├── benchmark.toml    the facts: authors, licence, data needed, task sets
├── builder.py        the tasks: data in, finished tasks out
├── score.py          the score: results in, one score out
└── ...               whatever the builder reads, such as questions and rules
```

How the tasks are made is up to the authors. One team fills questions into a text, one picks patients by rules, one runs a simulator.

Most authors start from a builder that exists:

- **Templates:** a question with blanks, filled once per case.
- **`medomni-v1`:** the builder of MedOmni-Bench, from 0.3. It picks patients by rules, and its task templates and its cohort, label and evidence files keep working. See [Build](../studio/build.md).

## The facts

`benchmark.toml` is plain text, so anyone can see what a benchmark needs before running its code.

```toml
protocol = 2
kind = "native"                 # or "adapted", for an existing benchmark
name = "my-benchmark"
version = "1.0"
title = "My benchmark"
authors = "Our lab"
license = "Apache-2.0"
measure = "accuracy, %"

[sets.full]
about = "every question"
tasks = 200

[[data]]
name = "mimic-iv"
version = "3.1"
get = "Request access on PhysioNet."
```

- **`tasks`** is the exact number of tasks. A machine that loses one notices.
- **`version`** of the data is exact. Another version gives other tasks, so the build stops.
- **An adapted benchmark** also names its paper, and its authors' code at one commit.

## The builder

`builder.py` holds one `TaskBuilder`. It writes each task as a normal Harbor task folder.

- The same data must give the same tasks, so it uses no clock and no random choice without a fixed seed.
- It stops with an error when a task can't be built.
- It is the authors' code and runs on your machine with your data in reach. Read it before you run it.

## The scorer

`score.py` holds one `Scorer`. It turns the results of one run into the authors' official score.

- It gets every task of the set, including those the agent did not finish.
- It gives one number, or the reason there is none. Other numbers go in `parts`.
- It calls no model and does not know which agent is tested.

## The two promises

Eight rules keep the promises. A broken rule stops the build.

**Privacy:** licensed data goes only where its licence allows.

| Rule | What is checked |
|---|---|
| No data in the recipe | Every file is text, and none holds a patient's id from your copy |
| Only named data | The builder is handed the data that `benchmark.toml` names, and no other |
| "Public" needs proof | Data is licensed unless its policy says open, or MedOmni fetched it itself |
| The licence's places | A model reads licensed data only where the policy allows |
| Closed network | A task with licensed data reaches the allowed models and nothing else |

**Parity:** every lab gets the same tasks.

| Rule | What is checked |
|---|---|
| The right data | Your copy is the version that `benchmark.toml` names |
| All tasks | The number of tasks is right, and none is there twice |
| The same tasks | The recipe gives the same tasks each time it is built |

## The fingerprint

Licensed tasks can't be shown to another lab. A fingerprint stands in for them. It holds two hashes:

- **`recipe`:** the same recipe, builder and data versions?
- **`tasks`:** the same finished tasks?

When both agree, the scores can be compared.

## What MedOmni leaves to the authors

Whether a task is set well: an answer the agent can see, or an unfair score. MedOmni has optional searches for both. They never stop a build.

## Where next

- [Write a benchmark](../../guides/write-a-benchmark.md): a small one, step by step.
- [Design principles](../principles.md): the rules behind the protocol.
- [Architecture](../architecture.md): where each part lives.
