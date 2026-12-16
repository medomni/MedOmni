# Design principles

## Data governance

- **Licenses.** Every use of a dataset follows its license and data use agreement. Source data never leaves the machine that holds the access.
- **Derived data.** Tasks, answers, traces and results built from a dataset count as patient data. They stay in the workspace. The repository holds only code, contracts, dataset packages, templates and recipes.
- **Policies.** Each dataset has a policy read from its license. `medomni bench run` refuses a model route the policy does not allow.

## Task reproducibility

- **Determinism.** The same template and cohort on the same data build the same atom tasks, byte for byte.
- **Rules, not lists.** Cohorts are published as recipes, never as lists of patients.
- **Verification.** Anyone with the data can rebuild a task from its config. The config hash shows whether two results used the same config; it doesn't show they used the same data. A local copy that differs under the same release name isn't detected.

## Structure

The last column names the projects each principle comes from.

| Principle | In MedOmni | Learned from |
|---|---|---|
| **One command** | Every user task is a `medomni` subcommand, grouped by project: `medomni bench …`, `medomni perception …`. | Terminal-Bench, SWE-bench |
| **Projects in one repository** | Bench, Perception and Studio each have their own package under `src/medomni/` and their own content folder. Bench and Perception depend only on Core; Studio may also use them. A project moves to its own repository, with its history, when it has its own owner, users and release schedule. | HELM and MedHELM, PyHealth; MONAI and OpenMMLab, which merged repositories back |
| **Versioned contracts** | Projects and plug-in packages depend only on contracts. A patch release only adds to a contract; other changes wait for a minor release. Files from the previous minor release still load. | MONAI bundles, scverse AnnData, `langchain-core`, the Harbor task format |
| **Locked core** | Only the MedOmni team changes Core. Core imports no project; projects register with it through entry points. Contributors add datasets, tasks and encoders, each started by a `new` command and checked by one check command. | pytest and MkDocs plug-ins, OpenMMLab registries |
| **Plug-in packages** | An outside `medomni-*` package adds agents, datasets, tasks or encoders without a pull request, in a content folder laid out like the repository and read by the same loader. Tasks on data that cannot leave an institution join this way. | HELM, Inspect, lm-eval-harness, Harbor registries |
| **Shared checks** | `medomni.core.testing` runs the same checks in MedOmni's CI and in a plug-in package's CI. | `langchain-tests`, `nf-core lint`, MONAI bundle CI |
| **Harbor as the runner** | Bench runs agents on Harbor. | Terminal-Bench |
| **Credit** | The history keeps each contributor's commits, with their author and date, and a `CONTRIBUTORS` file names everyone and what they built. Every model card and task template lists its authors. | MONAI bundles, MTEB, Terminal-Bench |

## Docs composition

- **Plain language.** Use the most direct word and the fewest words that state the fact. Avoid:
    - slogans and paired phrases ("one X, one Y")
    - contrasts set up for effect ("X, not Y")
    - modifiers that add no fact
- **Bullets.** When content is a list of items, steps or facts, write short bullets, one point each. A bullet need not be a full sentence.
- **Necessary.** Keep a line only if a reader needs it to use or understand MedOmni.
- **No overlap.** Each fact lives on one page; other pages link to it.
- **Complete.** Everything a user needs to run, read or extend this version is here.
- **Current terms.** Use this version's terms, and the same term everywhere.
- **Minimal structure.** Add a page only when no existing page can hold the content.

## What MedOmni does not do

[Home](../index.md) says what MedOmni does. It leaves the following to others.

- **Build agents.** You bring your own.
- **Train models.** No training data export.
- **Host data or results.** No datasets and no leaderboard.
- **Serve as an encoder library.** Encoders are kept as tools for runs.
- **Run clinical review for others.** Each benchmark's designers review their own tasks.

## Acknowledgements

MedOmni builds on other open projects. The Structure table above names the source of each principle; this section says what MedOmni takes from each.

| Project | What MedOmni takes from it |
|---|---|
| Harbor | Bench runs agents on Harbor. MedOmni also follows its path: running comes first and publishing later, one short command for each function, and a reference agent that must score perfectly checks every published benchmark. |
| Terminal-Bench, SWE-bench | Every user task is one subcommand, and an agent is scored as a whole. |
| MONAI | Versioned contracts, and the same checks for the repository and for outside packages. |
| MEDS | The event table follows the Medical Event Data Standard. |
