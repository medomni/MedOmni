# Rebuild a task set

Build a published task set from your own copy of the data. The recipe is public and the data stays with you, so you get the same tasks as every other lab.

## Before you start

- Your copy of each dataset is connected. See [Connect your data](connect-your-data.md).
- Your workspace is on a disk with room for the cache and the tasks.

## MedOmni-Bench

1. Load each dataset into the cache. This is slow the first time only.

    ```bash
    medomni cache build mimic-iv
    ```

2. Build the set, under every arm it lists.

    ```bash
    medomni studio task build --set medomni-bench/v1
    ```

3. Check it. Each `<template>@<cohort>` is listed as passing or failing.

    ```bash
    medomni studio task check --set medomni-bench/v1
    ```

`medomni bench run` runs the [checks on built tasks](../learn/core/built-tasks.md#checks-on-any-built-task) again before it starts.

**Did you get the same tasks?** Every result carries the task's [config hash](../learn/studio/tasks.md#config-hash). The same hash means the same task config. It does not show that your copy of the data is the same: for that, compare the patient counts of each step in your build manifests by hand.

## The other benchmarks

The README in each folder of [`benchmarks/`](https://github.com/medomni/MedOmni/tree/main/benchmarks) says which data it needs. MedOmni downloads what is open.

1. Connect each licensed dataset, with the version the README names:

    ```bash
    medomni bench data connect <dataset> --version <version> --path /path/to/your/copy
    ```

2. Build the set:

    ```bash
    medomni bench build --set medagentsbench/small
    ```

3. Check it. Docker and Harbor must be ready, as in [Test your agent](test-your-agent.md#before-you-start).

    ```bash
    medomni bench check --set medagentsbench/small
    ```

`check` calls no model. It tests the eight rules of the [Benchmark protocol](../learn/core/protocol.md), then runs four fixed agents: the right answer, no answer, a wrong one and a malformed one.

**Did you get the same tasks?** Compare `fingerprint.json`, in `~/.medomni/built/medagentsbench/small/`, with the other lab's. It holds no patient data.

**Is it still the authors' benchmark?** This compares your set with what the authors published:

```bash
medomni bench parity --set medagentsbench/small
```

!!! warning "Keep data local"
    The cache, built tasks, answers, traces and results contain patient data. Do not commit, upload or share them.

## Where next

- [Test your agent](test-your-agent.md): run on the set you built.
- [Build](../learn/studio/build.md): how MedOmni-Bench builds its tasks, step by step.
- [Cache](../learn/core/cache.md): what the cache holds.
