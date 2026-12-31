# Design principles

MedOmni is the infrastructure for benchmarking medical intelligence. Every change is checked against the rules on this page.

## The rules

1. **Protected Core.** The foundations live only in the Core. Other parts cite them and keep no copy.
2. **Shared only.** MedOmni takes care only of what benchmarks share. A benchmark with a special case changes its own folder.
3. **Harbor, unchanged.** Harbor has one job: evaluating an agent. MedOmni does not rebuild it or wrap it.
4. **Only what is needed.** The Core holds what every benchmark needs. The Pipeline holds what someone needs to build and run their own benchmark. What a benchmark can run without goes in Tools.
5. **One direction.** The Core knows no other part. The Pipeline knows only the Core. A benchmark follows the Core, runs through the Pipeline and may use Tools.
6. **One way.** Every benchmark is made, run and scored the same way, MedOmni-Bench included.
7. **One hub.** `benchmarks/` holds every benchmark. We encourage new ones designed in MedOmni.
8. **Data stays local.** MedOmni hosts no data, no built tasks and no leaderboard.
9. **Compatible.** Each version keeps every function of the previous one. A function may move or change its name, and is removed only when MedOmni's owner says so. Old commands and task sets still run, and saved runs keep their scores.

## Privacy

- **Licences.** Every use of a dataset follows its licence and data use agreement.
- **Derived data.** Tasks, answers, traces and results built from a licensed dataset count as patient data. They stay in the workspace.
- **Policies.** Each dataset has a policy, written from its licence. MedOmni refuses a model route the policy does not allow.
- **Licensed by default.** Data counts as licensed until there is proof that it is open.

## Parity

- **Rules in place of lists.** A recipe holds the rules that pick patients. It never holds a patient's id.
- **Same tasks.** The same recipe and data build the same tasks, byte for byte.
- **Fingerprint.** Each built task set has one. It shows whether two labs used the same recipe, and whether they got the same tasks.

[Benchmark protocol](core/protocol.md#the-two-promises) lists the checks behind both promises.

## Who decides what

| Question | Decided by |
|---|---|
| What a recipe is, and what is promised | The Core. A change comes alone, and MedOmni's owner approves it |
| How the promises are checked | The Pipeline |
| How tasks are made, whether they are fair, and how they are scored | The benchmark's authors |
| What a dataset's licence allows | The dataset's policy |

## Engineering

| Principle | In MedOmni | Learned from |
|---|---|---|
| **One command** | Everything a user does is a `medomni` subcommand. | Terminal-Bench, SWE-bench |
| **Versioned contracts** | A patch release only adds to a contract. Files from the previous minor release still load. | MONAI bundles, scverse AnnData, `langchain-core`, the Harbor task format |
| **Plug-in packages** | An outside `medomni-*` package adds agents, benchmarks, datasets, tasks or encoders without a pull request. Work on data that cannot leave an institution joins this way. | HELM, Inspect, lm-eval-harness, Harbor registries |
| **Shared checks** | The same checks run in MedOmni's CI and in a plug-in package's CI. | `langchain-tests`, `nf-core lint`, MONAI bundle CI |
| **Credit** | Each merged change keeps its contributor as the author. Every benchmark and model card names its authors. | MONAI bundles, MTEB, Terminal-Bench |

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
- **Judge a task for its authors.** Leaked answers, unfair scores and clinical review are the work of each benchmark's authors. MedOmni offers optional searches that help.

## Acknowledgements

MedOmni builds on other open projects. The Engineering table above names the source of each principle; this section says what MedOmni takes from each.

| Project | What MedOmni takes from it |
|---|---|
| Harbor | Harbor runs every agent, unchanged. MedOmni's folders follow the layout of Harbor's repository. A reference agent that must score perfectly checks every published benchmark, as in Harbor. |
| Terminal-Bench, SWE-bench | Every user task is one subcommand, and an agent is scored as a whole. |
| MONAI | Versioned contracts, and the same checks for the repository and for outside packages. |
| MEDS | The event table follows the Medical Event Data Standard. |
