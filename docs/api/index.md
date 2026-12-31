# Python API

The `medomni` package has one subpackage per part: `core`, `pipeline` and `tools`. The command calls these modules; use them directly to script MedOmni from Python.

| Module | Holds |
|---|---|
| `medomni.core` | The form of a recipe, the names of the eight rules and the fingerprint. See [Benchmark protocol](../learn/core/protocol.md). |
| `medomni.pipeline.contracts` | The versioned contracts: a typed model and a validator for each. See [Contracts](../learn/core/contracts.md). |
| `medomni.pipeline.plugins` | Finds the entry points of MedOmni's parts, and the plug-in packages' content folders and entry points. |
| `medomni.pipeline.testing` | The testing kit: `run_checks()`, for use in a plug-in package's own tests. |
| `medomni.pipeline.cli` | The `medomni` command. |
| `medomni.pipeline.loading` | The format readers, and the loader that runs a dataset package through them into its event table. |
| `medomni.pipeline.families` | The family registry, the converter interface and the dummy-data generator (`medomni.pipeline.families.dummy`). |
| `medomni.pipeline.tasks` | Built tasks: the atom layout, task sets, the checks on built tasks and the atom's shared Harbor parts. See [Built tasks](../learn/core/built-tasks.md). |
| `medomni.pipeline.builders` | `TaskBuilder`, the interface every task builder follows, and the `medomni.builders` group. |
| `medomni.pipeline.cache` | The cache backend call, the `folder` and `none` backends, and the cache commands. |
| `medomni.pipeline.evaluate.runs` | The runner interface, the agent runner on Harbor, and the replay agent (which repeats recorded runs with no model calls); run and prediction records. |
| `medomni.pipeline.evaluate.arms` | The run side of the four built-in arms. |
| `medomni.pipeline.evaluate.scoring` | The scorer and the behaviour metrics. |
| `medomni.pipeline.evaluate.metrics` | The metrics `auc`, `qwk` and `mae`. |
| `medomni.tools.perception.registry` | The encoder catalogue: model cards, image builds and pulls. |
| `medomni.tools.perception.runtime` | The encoder interface, one decoder per family, and the serving code built into every image. |
| `medomni.tools.perception.gateway` | The gateway service: catalogue, router and evidence. |
| `medomni.tools.perception.sidecar` | The perception service: the gateway beside each atom task's agent, with the call budget, family filter and call log. The agent runner starts it through `medomni.services`. |
| `medomni.pipeline.construct.build` | The `medomni-v1` builder: its recipe format (`medomni.pipeline.construct.build.contracts`) and engine, the task steps, cohort selection, its checks, the arms' build side and config hashes. |
| `medomni.pipeline.construct` | The tools for a benchmark's authors, one subpackage per kind: survey, propose, review (with the audit), preview, assets, report. |

- `medomni.core` imports nothing else in MedOmni.
- `medomni.pipeline` imports `medomni.core`. Within it, the evaluate stage never imports the construct stage; construct may import evaluate.
- `medomni.tools` imports `medomni.core` and the code both stages share, never a stage.
- Each part registers its commands, checks and audit checks through entry points; see [How MedOmni finds its parts](../learn/architecture.md#how-medomni-finds-its-parts-and-plug-ins).
- The 0.3 module names, such as `medomni.bench`, still work and give the same modules. [Architecture](../learn/architecture.md#where-the-03-folders-went) lists them.

## Where next

- [Commands](../cli/index.md): the same functions as commands.
- [Architecture](../learn/architecture.md): how the modules fit.
