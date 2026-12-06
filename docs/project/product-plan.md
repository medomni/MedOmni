# Product plan

Where MedOmni is going, who it is for, and how each step is tested.

## Where we are going

MedOmni is the infrastructure for benchmarking medical intelligence. The ecosystem we are building has four parts:

- **Data:** recipes turn licensed datasets into tasks. Recipes are shared; patient data never is.
- **Medical intelligence:** agents and foundation models are tested on the same tasks.
- **Evaluation:** results from different labs can be compared and explained.
- **Community:** benchmark designers outside the team build and publish their own benchmarks.

## Stages

| Stage | Goal |
|---|---|
| Short term | A new benchmark designer can build a benchmark and use a benchmark from the docs alone |
| Medium term | Groups outside the team rebuild MedOmni-Bench and publish benchmarks of their own |
| Long term | Several groups maintain benchmarks on several datasets, with agents and foundation models tested and compared across labs |

## Assets

| Asset | Where | What it is |
|---|---|---|
| MedOmni repository | GitHub | The code, the recipes and the first benchmark, MedOmni-Bench |
| MedOmni user test repository | GitHub | The scenarios that test MedOmni as a new user would |
| MedOmni package | PyPI | The installable release |
| MedOmni docs | Website | The guides and reference for benchmark designers |

## Who MedOmni is for

MedOmni is for benchmark designers, who build a benchmark or use one. [Home](../index.md) describes the two jobs; the steps of each follow.

### Build a benchmark

| # | Step | What it means | Tested by |
|---|---|---|---|
| B1 | Prepare the data | Bring a dataset into the form MedOmni reads | Scenario 6 |
| B2 | Define the tasks | Write the recipe: who is included, the answer, and what the model may see | Scenario 4 |
| B3 | Check the tasks | Confirm the tasks are correct and leak no answer | Scenario 4 |
| B4 | Share the benchmark | Publish the recipe and the list of tasks, never the data | Scenario 5 |

### Use a benchmark

| # | Step | What it means | Tested by |
|---|---|---|---|
| U1 | Get the benchmark | Set up MedOmni and rebuild the tasks from your own copy of the data | Scenarios 1, 2 |
| U2 | Run it | Run what you want to test on the tasks | Scenarios 1, 3 |
| U3 | Read the results | See the scores and why a case failed | Scenario 3 |
| U4 | Compare | Set your results beside those of other systems and other labs | Scenario 3 |

## Scenarios

A scenario is one specific situation. Scenarios differ in the data held, the goal and the starting point.

| # | Holds | Wants | Steps |
|---|---|---|---|
| 1 | No data | To try MedOmni once, in one sitting | U1, U2 |
| 2 | A licensed copy of MIMIC-IV | To rebuild a published benchmark and get the same tasks | U1 |
| 3 | A rebuilt benchmark and their own agent | To run the agent, see why it fails, and compare scores with another lab | U2, U3, U4 |
| 4 | A licensed copy of AI-READI | A new diabetes task on it | B2, B3 |
| 5 | Tasks built on licensed data | To publish them as a plug-in package | B4 |
| 6 | A dataset MedOmni does not support | To add it | B1 |

## How a scenario is tested

A dummy user, an AI agent, works through the scenario with only the public docs and writes down where it gets stuck. The tests live in the MedOmni user test repository, so the dummy user is an outsider who sees nothing internal.

1. **Clean environment.** A fresh container, a fresh clone, no memory of earlier runs.
2. **Public docs only.** Each time the dummy user has to read the source code, that is a finding.
3. **Dummy data only.** Licensed records are never given to a dummy user. A run on real data is done by a person who holds the licence.
4. **Pinned version.** The run records the MedOmni version it tested.

The output of a run is a friction log: each step with one mark.

| Mark | Meaning | What happens next |
|---|---|---|
| Smooth | Worked as the docs said | The scenario can become a worked example in the docs |
| Slow | Worked, but needed guessing or several tries | An issue, considered for the next stage |
| Blocked | Could not continue without help | An issue, considered for the next stage |
| Docs gap | The docs did not say what was needed | Fixed in the docs |
| Wrong | The docs or the command output were incorrect | Fixed in the docs or the code |

A dummy user is more patient and more skilled than most people. So one real benchmark designer also tries one scenario for each release and fills the same friction log.

## Where next

- [Home](../index.md): what MedOmni does and who it is for.
- [Design principles](../learn/principles.md): the rules MedOmni is built on.
