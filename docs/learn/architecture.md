# Architecture

How the parts of MedOmni fit together, and where each one lives.

## The parts

```text
  Hub: benchmarks/                               Tools: optional extras
  MedOmni-Bench, MedAgentBench, ...  --may use-->  Perception
          | runs through                               | adds to a run
          v                                            v
  Pipeline
  Construct (build the tasks and check them)  -->  Evaluate (run and score)
  -------------------------------------------------------------------------
  Core: the protocol, and the promises of privacy and parity

  Harbor runs the built tasks. Licensed data stays in a local folder.
```

| Part | Holds | May use |
|---|---|---|
| Core | The form of a recipe, the names of the eight rules, the fingerprint | Nothing else in MedOmni |
| Pipeline | Construct, evaluate, the checks, dataset readers, the cache, the `medomni` command | Core |
| Tools | What a benchmark can run without. Today: Perception, the encoders behind one gateway | Core, Pipeline |
| Hub | One folder per benchmark | All of the above |

## Repository layout

```text
MedOmni/
├── benchmarks/              the Hub: one folder per benchmark
│   ├── medomni-bench/       native: designed in MedOmni
│   └── medagentbench/       adapted: converted from published work
│       ├── benchmark.toml   the facts
│       ├── builder.py       how its tasks are made
│       ├── score.py         how its score is computed
│       └── templates/       its questions
├── datasets/                one folder per dataset: how to read it, and its policy
│   └── families/            one file per kind of input, such as a 12-lead ECG
├── tools/                   optional tools, one folder per tool
│   └── perception/encoders/ <family>/<encoder>/, built into images
├── examples/                files to copy: agent settings and a sample plug-in
├── src/medomni/
│   ├── core/                small and protected
│   │   ├── protocol.py      the form of a recipe
│   │   └── promises.py      privacy, parity and the fingerprint
│   ├── pipeline/
│   │   ├── construct/       build a task set from a recipe and your data
│   │   ├── evaluate/        run it in Harbor, and score it
│   │   ├── checks/          the checks behind the eight rules
│   │   ├── review/          optional searches for a benchmark's authors
│   │   └── data/            dataset readers
│   └── tools/
│       └── perception/      the gateway and the encoder catalogue
├── docs/
└── tests/                   one folder per part
```

- **Content at the top, software in `src/`.** People contribute to `benchmarks/`, `datasets/`, `tools/` and `examples/`.
- **The same shape as Harbor.** A folder that does the same job as one of Harbor's sits in the same place.
- **Pipeline or Tools.** What every benchmark needs goes in the Pipeline. What a benchmark can run without goes in Tools.
- **No data.** A dataset folder says how to read the data and holds none.

## One run, step by step

| Step | Who | What happens |
|---|---|---|
| 1. Construct | Pipeline | Hands your data to the benchmark's builder, checks each task against the eight rules, and writes the fingerprint |
| 2. Run | Harbor | Gives the agent an environment for each task and records what it does |
| 3. Score | Pipeline | Hands the results to the benchmark's scorer, and saves the score with its fingerprint |

MedOmni and Harbor meet in two places: the tasks and run settings that MedOmni writes, and the results it reads back.

## Where the 0.3 folders went

| 0.3 | 0.4 |
|---|---|
| `bench/benchmarks/` | `benchmarks/` |
| `studio/datasets/` | `datasets/`; the questions and labels of MedOmni-Bench go to its own folder |
| `bench/agents/` | `examples/agents/` |
| `core/families/` | `datasets/families/` |
| `perception/encoders/` | `tools/perception/encoders/` |
| `perception/deployed.yaml`, `perception/deployment.yaml` | `tools/perception/` |
| `medomni.bench` | `medomni.pipeline.evaluate` |
| `medomni.studio` | `medomni.pipeline.construct` |
| `medomni.perception` | `medomni.tools.perception` |
| Shared code in `medomni.core` | `medomni.pipeline` |

`docs/`, `tests/` and `release/` stay where they are. The commands `medomni bench`, `medomni studio` and `medomni perception` keep working, and so do plug-in packages whose folders follow the 0.3 layout.

## Components

Every component of 0.3 has a place in 0.4.

| Component | 0.3 module | Part and folder in 0.4 | Does |
|---|---|---|---|
| Command | `medomni.core.cli` | Pipeline, `cli/` | The `medomni` command. Finds each part's subcommands through entry points; see [Commands](../cli/index.md). |
| Contracts | `medomni.core.contracts` | Pipeline, `contracts/` | The versioned formats, each with a typed model and a validator. See [Contracts](core/contracts.md). |
| Plug-ins | `medomni.core.plugins` | Pipeline, `plugins/` | Finds the entry points of MedOmni's parts, and the content folders and entry points of plug-in packages. |
| Testing kit | `medomni.core.testing` | Pipeline, `testing/` | Runs the registered checks. Plug-in packages import it for their own CI. |
| Loading | `medomni.core.loading` | Pipeline, `loading/` | The format readers, and the loader that turns a dataset into its event table. |
| Families | `medomni.core.families` | Pipeline, `families/` | The family registry, the converter interface and the dummy-data generator. |
| Cache | `medomni.core.cache` | Pipeline, `cache/` | The `folder` and `none` backends, and the cache commands. See [Cache](core/cache.md). |
| Built tasks | `medomni.core.tasks`, `medomni.core.builders` | Pipeline, `tasks/` and `builders.py` | The atom layout, task sets, the checks on built tasks, and the builder interface. See [Built tasks](core/built-tasks.md). |
| Harness | `medomni.bench.runs` | Pipeline, `evaluate/` | Turns a task set into Harbor jobs, and records runs and prediction records. |
| Arms | `medomni.bench.arms` | Pipeline, `evaluate/` | The run side of the four built-in arms, each found by its registered name. |
| Scorer | `medomni.bench.scoring` | Pipeline, `evaluate/` | Scores complete tasks from their prediction records, one score record per target. |
| Build | `medomni.studio.build` | Pipeline, `construct/` | The `medomni-v1` builder: task templates, cohorts, labels and evidence, the arms' build side, and config hashes. See [Build](studio/build.md). |
| Studio tools | `medomni.studio` | Pipeline, `construct/` | Survey, propose, review (with the audit), preview, assets and report. |
| Gateway | `medomni.perception.gateway` | Tools, `perception/` | The HTTP service in front of every encoder. |
| Registry | `medomni.perception.registry` | Tools, `perception/` | The encoder catalogue: model cards, images, pulls and the encoder check. |
| Perception service | `medomni.perception.sidecar` | Tools, `perception/` | The gateway beside each task's agent, with the call budget, family filter and call log. |

Plug-in packages written for 0.3 import the old module names. Those names keep working.

## How MedOmni finds its parts and plug-ins

The `medomni` command finds its parts through entry points in MedOmni's own `pyproject.toml`:

- subcommands, such as `medomni bench …`, in `medomni.commands`
- the checks behind the check commands, and the audit checks, in `medomni.checks`
- content kinds, each a folder pattern and its contract, in `medomni.content`
- a service that a run starts beside the agent, such as the perception service, in `medomni.services`

Outside packages add agents, datasets, tasks and encoders the same way. [Plug-ins](core/plugins.md#what-a-package-can-add) lists what a package can add, with its check.

## Diagrams

![C1: MedOmni in context](../assets/c1-context.drawio.svg)

![C2: the containers, grouped by part](../assets/c2-containers.drawio.svg)

![C3: the components inside the medomni package](../assets/c3-components.drawio.svg)

![C1 to C3 nested: the system, its containers, and the package components](../assets/c1-c3-overview.drawio.svg)

## Where next

- [Benchmark protocol](core/protocol.md): what a recipe is.
- [Design principles](principles.md): the rules behind this layout.
- [Reference](../reference/tasks.md): the contracts each part reads and writes.
- [Commands](../cli/index.md): every subcommand.
