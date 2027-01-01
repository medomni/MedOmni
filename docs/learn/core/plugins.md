# Plug-ins

A plug-in package is an outside Python package, named `medomni-<name>`, that adds agents, datasets, tasks, benchmarks, encoders, arms, task builders, construct tools or family converters without a pull request. Use one when the work should stay in your repository, for example tasks on data that cannot leave your institution. [Contribute](../../guides/contribute.md) compares it with a pull request.

## Content folder

Agents, datasets, tasks, benchmarks and encoders are files. A plug-in package ships them in one folder, laid out like MedOmni's repository:

```text
medomni_myname/content/
├── benchmarks/<benchmark>/
│   ├── benchmark.yaml             the benchmark card
│   └── sets/<set>.yaml            its task sets
├── datasets/<dataset>/            dataset package, with hooks/ and tasks/<template>/
├── examples/agents/<agent>.yaml
└── tools/perception/encoders/<family>/<encoder>/
```

- The package registers the folder with one entry point, in the `medomni.plugins` group.
- MedOmni reads the repository first, then each plug-in folder, with the same loader. A piece in a plug-in folder works as it would in the repository.
- `medomni studio data new` and `medomni studio task new` write into this folder when you run them inside it. They need no clone.
- A task on a built-in dataset goes in `datasets/<dataset>/tasks/<template>/`, with no dataset package beside it. It uses that dataset's labels.
- Moving a piece between a plug-in and the repository is a folder copy.
- A folder laid out for 0.3, with `bench/`, `studio/` and `perception/` at the top, still loads.

## Example

A package with a dataset, a task and a converter lists two entry points in its own `pyproject.toml`:

```toml
[project]
name = "medomni-myname"
dependencies = ["medomni>=0.4,<0.5"]

[project.entry-points."medomni.plugins"]
myname = "medomni_myname:content"

[project.entry-points."medomni.converters"]
my-format = "medomni_myname.converters:MyFormat"
```

After `pip install medomni-myname`, its dataset and task appear in the `medomni studio` commands.

Install the package as a wheel or in editable mode. Zip installs are not supported: they give no real folder, so hooks cannot load.

## Steps

1. Copy the example package, [`examples/medomni-example`](https://github.com/medomni/MedOmni/tree/main/examples/medomni-example), and rename it. It adds one dataset, one task, one encoder and one benchmark, on generated data.
2. Replace the pieces in its content folder, laid out as above, and delete the kinds you don't need. The Add pages cover each piece.
3. Register the folder with one entry point, as in the example. Register each Python piece in the group for its kind; see [Python pieces](#python-pieces).
4. In your package's CI, run [the testing kit](#the-testing-kit).
5. Install it as a wheel or in editable mode.

## Check

```bash
medomni plugins --check
```

It reads every installed piece, checks it, and lists each package with what it adds and any errors. With `--check` it also runs [the testing kit](#the-testing-kit). It exits with an error when anything fails.

## What a package can add

| Piece | Start with | Check with |
|---|---|---|
| A dataset | `medomni studio data new` | `medomni studio data check` |
| A task | `medomni studio task new` | `medomni studio task check` |
| An encoder | `medomni dev perception new` | `medomni dev perception check` |
| A benchmark | [Write a benchmark](../../guides/write-a-benchmark.md), in `benchmarks/<benchmark>/` | `medomni bench check --set <benchmark>/<set>` |
| A benchmark of templates and cohorts | A card and its task sets in `benchmarks/<benchmark>/` | `medomni studio task check --set <benchmark>/<set>` |
| An arm | [Arms](../bench/runs.md#arms) | `medomni studio task build --set <benchmark>/<set>`, on a set that lists it |
| A task builder | [Write your own builder](built-tasks.md#write-your-own-builder) | `medomni bench run --set <benchmark>/<set>`, on what it builds |
| A cache backend | [Backends](cache.md#backends) | `medomni cache build <dataset>` |
| A construct tool | Its kind's interface | `medomni dev studio check` |

A package cannot add a metric or a runner yet, or give the agent tools beyond the perception service.

## The testing kit

The testing kit checks everything the installed plug-in packages add, with no data, no keys and no Docker. `medomni plugins --check` runs it:

| Check | What must hold |
|---|---|
| `contracts` | Every file follows its contract, and no name clashes |
| `datasets` | Each dataset package passes the checks across its files, and its dummy data can be written and loaded |
| `encoders` | Each encoder's card and Dockerfile pass, and its adapter gives the responses in `expected.json` on its test data |

In your package's tests, call it from Python, then run your own task set on generated data:

```python
from medomni.pipeline.testing import run_checks

def test_medomni_checks_pass():
    assert not [f"{r.name}: {r.message}" for r in run_checks() if not r.ok]
```

Your CI installs `medomni` and your package, then runs the tests; it needs no clone. MedOmni's own CI does the same with the example package on every pull request.

Building an encoder's image is a separate step, with Docker, from a clone of MedOmni: `medomni dev perception check <encoder-folder>`. The perception service starts built-in encoders only, so a plug-in's encoder can be checked and built but not yet used in a run.

## How it works inside

### Content kinds

- Each part registers its content kinds in `medomni.content`: a folder pattern, such as `datasets/*/dataset.yaml`, and the contract its files follow.
- Finding the folder runs none of the package's code. Python in a dataset's `hooks/` is imported only when a build uses it.

### Python pieces

Pieces that are Python code register one entry point each, in the group for their kind:

| Group | Registers | Used by |
|---|---|---|
| `medomni.commands` | A top-level command | The `medomni` command |
| `medomni.checks` | Checks for the testing kit | [The testing kit](#the-testing-kit) |
| `medomni.content` | A content kind: a folder pattern and its contract | The loader and `medomni dev contracts check` |
| `medomni.converters` | A [family converter](families.md#family-converters) for a format several datasets share | The cache, for a builder |
| `medomni.builders` | A [task builder](built-tasks.md#write-your-own-builder) | Construct |
| `medomni.caches` | A [cache backend](cache.md#backends) | The cache |
| `medomni.services` | A service a run starts beside the agent, such as Perception's perception service | The agent runner |
| `medomni.arms` | An [arm](../bench/runs.md#arms) by name, and what the run attaches | The agent runner |
| `medomni.arm_builds` | An arm's build side for one builder, named `<builder>:<arm>` | That builder |
| `medomni.tools` | A construct tool of one kind | Construct |
| `medomni.runners` | The runner for one kind of intelligence | Evaluate |
| `medomni.metrics` | A metric a target may name | The scorer |

- MedOmni registers its own pieces in the same groups, such as the four built-in arms and the builder `medomni-v1`.
- `medomni.runners` and `medomni.metrics` hold only MedOmni's own pieces for now: the agent runner, and `auc`, `qwk` and `mae`.

### How MedOmni loads them

- **Names.** Each piece is named `<package>:<name>`, such as `medomni-myname:my-task`. Built-in pieces use the package `medomni`.
- **Collisions.** A plug-in command that reuses a built-in command name is skipped with a warning, and the built-in runs. Two other pieces of one kind with the same name are both listed with an error, and neither is loaded.
- **Lazy loading.** At start, a command reads entry-point names and folder paths only. A piece is read or imported when a command first uses it.
- **Validation.** Each piece is checked against its [contract](contracts.md) when it is read. A piece that fails is listed with its error and not used.
- **Same as built-in.** A loaded piece works in every command as a built-in piece does. The one exception is an encoder, which the perception service does not start yet.

### Where it lives

- `src/medomni/pipeline/plugins/`: finding content folders and entry points
- `src/medomni/pipeline/testing/`: the check runner

## Where next

- [Contribute](../../guides/contribute.md): what you can add, and where it can live.
