# Changelog

## 0.4.0

Rebuild published medical benchmarks from your own licensed data, and run your agent on them.

**New**

- One folder per benchmark, in `benchmarks/`. MedOmni-Bench is one of them.
- Nine outside benchmarks, converted from their authors' work. M4Bench and MedHorizon have a place in `benchmarks/` and come in a later version.
- The [benchmark protocol](https://medomni.ai/docs/learn/core/protocol/): three files make a benchmark. [Write a benchmark](https://medomni.ai/docs/guides/write-a-benchmark/) shows how.
- `medomni bench build`, `check`, `run` and `score` for every benchmark in `benchmarks/`, and for your own in a private folder.
- A fingerprint on every score, so two labs can tell whether they used the same tasks.
- Dummy datasets, to try a licensed benchmark before you have the licence. Always labelled "dummy test".
- `medomni studio task new` and `data new` work from a `pip` install, and a plug-in can add tasks to a built-in dataset.

**Before you upgrade**

- Folders and Python modules have moved. See [Architecture](https://medomni.ai/docs/learn/architecture/#where-the-03-folders-went).
- A converted benchmark asks which version your data copy is: `medomni bench data connect <name> --version <version> --path <folder>`.
- The 0.3 commands, task sets and plug-in packages keep working, and saved runs keep their scores.
- A task's config hash names the MedOmni release, so every hash is new in 0.4.0. MedOmni-Bench's tasks and their versions are the same as in 0.3.3. In one table, scores of the two releases are marked "configured differently".

**Known limits**

- Six MedOmni-Bench questions show the agent the answer, or much of it, as they do in 0.3.3. [Which ones](https://github.com/medomni/MedOmni/blob/main/benchmarks/medomni-bench/README.md#known-leaks).

## 0.3.3

Try MedOmni in about a minute. Install it, then run your first benchmark with one command. No licence, key or Docker needed.

```bash
pip install medomni
medomni bench run --agent stand-in --set medomni-bench/first-run
```

**New**

- A first benchmark that runs on generated data.
- Corrected VitalDB tasks, and two new ones.
- An example plug-in to copy, and `medomni plugins --check` to test your own.
- A warning when other people can read your workspace.
- Help for every command.

**Before you upgrade**

- Rebuild your tasks before you compare scores with 0.3.0.
- Every `medomni bench run` starts a new run. It does not resume an old one.
- Developer commands now start with `medomni dev`.

**Fixed**

- Error messages now tell you what to do next.
- Progress is correct for finished runs.

**Not working yet**

- You still need a clone to create a new task or dataset.
- Encoders from a plug-in cannot be used in a run.
- The `medomni-bench/smoke-dummy` task set does not build.

## 0.3.0

The first public release, a beta. See the [release on GitHub](https://github.com/medomni/MedOmni/releases/tag/v0.3.0).
