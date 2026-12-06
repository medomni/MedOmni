# MedOmni

The infrastructure for benchmarking medical intelligence.

MedOmni turns licensed medical data into benchmarks that anyone with the same licence can rebuild. You publish the recipe. The patient data never leaves your machine.

## Who it is for

MedOmni is for benchmark designers. A benchmark designer does one of two jobs:

| You want to | Start here |
|---|---|
| **Build a benchmark:** turn licensed data into tasks that others can rebuild | [Add a task](guides/add-a-task.md) |
| **Use a benchmark:** rebuild a published benchmark from your own copy, run it, and compare scores | [Rebuild a task set](guides/rebuild-a-task-set.md) |

New to MedOmni? [Get started](get-started.md) runs a first benchmark on generated data, with no licence and no keys.

## What MedOmni does

| Function | What you do |
|---|---|
| **Build** | Turn licensed data into tasks with a recipe |
| **Share** | Publish the recipe and the list of tasks, never the data, so others rebuild the same tasks |
| **Run** | Run an agent on the tasks and get scores |

## How it works

1. **Data becomes tasks.** MedOmni reads each dataset into one event table. A recipe then selects the patients, the answers and the evidence. Recipe and data together give the tasks.
2. **Tasks go to what you test.** An agent reads each task and answers. It can call medical encoders for data such as ECGs and images.
3. **Answers become scores.** A fixed scorer marks every answer, so scores from different labs can be compared.

## Data use and patient privacy

MedOmni respects the data use agreement of every dataset it supports. No patient data ships with MedOmni. What is built from patient data stays on your machine; only recipes and task lists are published.

## What supports the two jobs

- **Encoders:** models that read one kind of medical data for an agent.
- **Plug-in packages:** your own package for tasks and datasets that cannot be public.
- **Dummy data:** generated records, so every command can be tried without a licence.

## Where next

- [Get started](get-started.md): install and score a first run on dummy data.
- [Concepts](learn/concepts.md): the terms used across these docs.
- [Recipes](learn/studio/recipes.md): how a recipe selects patients, answers and evidence.
- [Add a task](guides/add-a-task.md): write a task and publish it.
