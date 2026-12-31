# Concepts

The ideas behind MedOmni. Each entry links to the page with the details.

## Parts

**Core**
:   The protected foundation: the form of a recipe, and the promises of privacy and parity. Every other part follows it. See [Benchmark protocol](core/protocol.md).

**Pipeline**
:   The path every benchmark takes, in two stages. *Construct* builds the tasks from a recipe and your data, and checks them. *Evaluate* runs an agent on them and scores it. See [Architecture](architecture.md).

**Hub**
:   The folder `benchmarks/`, with one folder per benchmark.

**MedOmni-Bench**
:   Our own benchmark. It is native in the Hub and shows how to design one.

**Tools**
:   Optional extras that a benchmark can run without. Perception is the first. The functions an agent calls during a run are something else: these docs call them *agent tools*.

**Perception**
:   The encoders and the gateway that serves them. They turn data such as ECGs and images into evidence an agent can use. See [Use the encoders](../guides/use-the-encoders.md).

**Harbor**
:   The open framework that runs an agent on a task and records what it does. MedOmni uses it unchanged.

**Bench, Studio**
:   The names of two parts in 0.3. Bench is now the evaluate stage and Studio the construct stage. Their commands keep working.

## Data and encoders

**Dataset**
:   A source of patient data, used under its own license: MIMIC-IV, AI-READI, BDSP or VitalDB. MedOmni ships no data. A dataset package, which is configuration only, says how to read it. See [Datasets](studio/datasets.md).

**Event table**
:   The table every dataset becomes: one row per event, with raw files as `FILE//<family>` rows. Every later step reads it. See [Datasets](studio/datasets.md#event-table).

**Family**
:   A declared input format, such as 12-lead ECG at 500 Hz. Datasets supply files in families; encoders read them. See [Families](core/families.md).

**Encoder**
:   A containerised model or rule that reads one family and returns evidence: labels, events, text or embeddings, with their provenance and reliability. See [Encoders](perception/encoders.md).

**Gateway**
:   The HTTP service in Perception that lists encoders, serves their model cards and runs them. Agents and your own code call encoders through it. See [Gateway](perception/gateway.md).

## Evaluation

**Benchmark designer**
:   The user MedOmni is for. A benchmark designer builds a benchmark from licensed data, or uses a published one. See [Home](../index.md).

**Task template**
:   A clinical question with its targets, and an `agent` block with the agent's instruction and environment. A frozen template is the end of Make. See [Tasks](studio/tasks.md).

**Cohort**
:   In MedOmni-Bench, a file next to a template: who is included, at which prediction time, and how many per class. A template and a cohort are written `<template>@<cohort>`, and are one task with a version `N.X`. See [How MedOmni-Bench constructs its tasks](studio/recipes.md).

**Recipe**
:   Everything about a benchmark except the data. Together with your licensed data it gives the complete tasks. See [Benchmark protocol](core/protocol.md). In 0.3 the word meant only MedOmni-Bench's cohort, label and evidence files. They still work, and they never name patient ids. See [How MedOmni-Bench constructs its tasks](studio/recipes.md).

**Task construction**
:   The step that turns a recipe and your data into tasks. Each benchmark does it in its own way. See [Benchmark protocol](core/protocol.md).

**Task builder**
:   The part of a recipe that does the task construction. MedOmni-Bench uses the builder `medomni-v1`, which picks patients by rules; see [Build](studio/build.md).

**Scorer**
:   The part of a recipe that turns the results of a run into the authors' score. See [Benchmark protocol](core/protocol.md#the-scorer).

**Privacy, parity**
:   The two promises MedOmni makes about every benchmark. Licensed data goes only where its licence allows, and every lab gets the same tasks. See [Benchmark protocol](core/protocol.md#the-two-promises).

**Fingerprint**
:   Two hashes that show whether two labs used the same recipe and got the same tasks. See [Benchmark protocol](core/protocol.md#the-fingerprint).

**Atom task**
:   One patient's evidence and the question, at the patient's prediction time: the unit an agent runs. See [Built tasks](core/built-tasks.md#the-files).

**Task set**
:   A published list of `<template>@<cohort>` pairs, each pinned at its version, and the arms to build them under. It is named `<benchmark>/<set>`, such as `medomni-bench/v1`. Scores are compared on task sets. See [Tasks](studio/tasks.md#task-set).

**Benchmark**
:   One recipe folder in the Hub, with one or more task sets. A *native* benchmark is designed in MedOmni. An *adapted* one is an existing benchmark, converted and carried over as its authors made it.

**Dummy test**
:   The label on everything made from a dummy dataset: generated data in the shape of a licensed one, with invented values. It shows that a benchmark runs. Its scores are never listed beside real ones.

**Cache**
:   The results of slow steps, kept only to save time: a build with no cache gives the same atom tasks. See [Cache](core/cache.md).

**Intelligence**
:   The system being evaluated, with a kind. There is one kind, `agent`: a scaffold driving a model, described in an agent config. Records name it as `intelligence: {kind, name}`. See [Runs](bench/runs.md).

**Arm**
:   One way of giving the same tasks to the intelligence, compared side by side, as in a clinical trial: with encoders, without them, or adding input families rung by rung. A builder implements what the arm hides or shows; the run attaches the rest. See [Runs](bench/runs.md#arms).

## Extending MedOmni

**Contract**
:   A versioned format with the validator that checks it, such as the task template or the model card. Parts and plug-in packages depend only on contracts. See [Contracts](core/contracts.md).

**Extension point**
:   A place where contributors add to MedOmni: a benchmark, a dataset or an encoder. A `new` command writes the starting files of a dataset, a task or an encoder, and one check command checks them. It is filled by pull request or from a plug-in package. See [Contribute](../guides/contribute.md).
