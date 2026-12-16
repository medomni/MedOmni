# Changelog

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
