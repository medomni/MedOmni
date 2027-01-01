# MedOmni

The infrastructure for benchmarking medical intelligence.

Licensed medical data can't be shared, so benchmarks made from it can't be shared either. MedOmni shares the recipe instead:

**recipe + your licensed data = the complete tasks**

Anyone who holds the same data gets the same tasks back. The data never leaves the places its licence allows.

## Who it is for

MedOmni is for benchmark designers. A benchmark designer does one of two jobs:

| You want to | Start here |
|---|---|
| **Build a benchmark:** turn licensed data into tasks that others can rebuild | [Write a benchmark](guides/write-a-benchmark.md) |
| **Use a benchmark:** rebuild a published benchmark from your own copy, run it, and compare scores | [Rebuild a task set](guides/rebuild-a-task-set.md) |

New to MedOmni? [Get started](get-started.md) runs a first benchmark on generated data, with no licence and no keys.

## The parts

| Part | What it is |
|---|---|
| **Core** | The protected foundation: the form of a recipe, and the promises of privacy and parity |
| **Pipeline** | The path every benchmark takes: construct the tasks, then evaluate an agent on them |
| **Hub** | `benchmarks/`, one folder per benchmark |
| **MedOmni-Bench** | Our own benchmark in the Hub, and the example to learn from |
| **Tools** | Optional extras that a benchmark can run without, such as encoders that read ECGs and images |

## How it works

1. **Construct.** A benchmark's recipe reads your copy of the data and builds the tasks. MedOmni checks them against the [two promises](learn/core/protocol.md#the-two-promises).
2. **Evaluate.** [Harbor](https://github.com/harbor-framework/harbor) runs your agent on each task. The benchmark's own scorer then gives the score.
3. **Compare.** Every score carries a fingerprint. Two labs with the same fingerprint used the same tasks.

## Data use and patient privacy

MedOmni respects the data use agreement of every dataset it supports. It hosts no patient data and no built tasks. What is built from licensed data goes only where the licence allows.

## Try it without a licence

MedOmni can generate a dummy dataset in the shape of a licensed one, with invented values. Every task set, run and report made from it is labelled "dummy test". A dummy score shows that a benchmark runs, and nothing about the agent.

## Where next

- [Get started](get-started.md): install and score a first run on dummy data.
- [Concepts](learn/concepts.md): the terms used across these docs.
- [Benchmark protocol](learn/core/protocol.md): what a recipe is.
- [How MedOmni-Bench constructs its tasks](learn/studio/recipes.md): its cohort, label and evidence files.
- [Add a task](guides/add-a-task.md): add a question to MedOmni-Bench.
- [Plug-ins](learn/core/plugins.md): your own package, for tasks and datasets that cannot be public.
- [Design principles](learn/principles.md): the rules MedOmni is built on.
