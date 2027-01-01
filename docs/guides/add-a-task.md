# Add a task

Add a question to MedOmni-Bench, or to a benchmark made the same way. It is for a supported dataset, using labels and families MedOmni already has, or labels you add to the dataset's library.

For a benchmark of your own design, see [Write a benchmark](write-a-benchmark.md).

## Before you start

To add the task to MedOmni, work in a clone: [Get started](../get-started.md) shows how. To keep it in your own package, work in your [plug-in's content folder](../learn/core/plugins.md#content-folder); `pip install medomni` is enough.

## Steps

1. Create the template and a first cohort:

    ```bash
    medomni studio task new my-task --dataset vitaldb
    ```

    The task's full name is `vitaldb_my-task`.

2. Fill in `template.yaml`: the targets with each one's label and metric, the input, and the `agent` block with the statement, the prediction-time paragraph, environment and submission path. Give each label a `question`, or give the target its own. The agent sees the patient's whole record minus the labels' guards, so do not list leaking evidence again. The fields are in [Tasks reference](../reference/tasks.md#task-template).
3. Write a cohort in `cohorts/`: source population, prediction time, requirements and cohort selection (`select`). Add its test patients. See [Recipes reference](../reference/recipes.md#cohort-file).
4. Preview the counts on your copy, adjust the cohort, then build.

    ```bash
    medomni studio preview vitaldb_my-task@n20
    medomni studio task build vitaldb_my-task@n20
    ```

## Check

```bash
medomni studio task check vitaldb_my-task@n20
```

It checks:

- the template's fields and metrics
- that each target's label is in the library and states its window
- that the cohort's test patients give their expected results
- the [correctness checks](../learn/studio/build.md#correctness-checks): no answer in the evidence, events still ahead and images before the prediction time, enough patients, answers that vary, complete recordings, a closed network
- that staged files match their families

## Publish it

Once the check passes, publish the task so that others can rebuild it. You publish the recipe, never the data.

1. **Propose.** Have the task reviewed and signed off.
2. **Freeze.** A signed-off task is frozen. A later change raises its version.
3. **Publish.** Choose one of the two routes below.
4. **Others rebuild.** Anyone with the licence builds the task from its recipe and gets the same task. See [Rebuild a task set](rebuild-a-task-set.md).

| Route | For | How |
|---|---|---|
| Pull request | A task on openly licensed data | Open a pull request on the MedOmni repository. See [Pull requests](../project/pull-requests.md). |
| Plug-in package | A task on licensed or private data, or a benchmark of your own | Ship your own `medomni-<name>` package. See [Plug-ins](../learn/core/plugins.md). |

A published task is listed in a task set of its benchmark. [Tasks](../learn/studio/tasks.md) explains versions, hashes and task sets.

## Where next

- [Contribute](contribute.md): what else you can add.
- [Tasks reference](../reference/tasks.md): the task template contract.
- [Recipes reference](../reference/recipes.md): the cohort, label and evidence fields.
