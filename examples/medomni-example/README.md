# medomni-example

An example MedOmni plug-in package to copy. It adds one dataset, one task, one encoder and one benchmark. The data is generated: no patient values, no licence, no key.

## Try it

From a clone of MedOmni:

```bash
pip install -e . -e examples/medomni-example
medomni plugins --check
medomni bench run --agent stand-in --set example/first-run
medomni bench score --set example/first-run
```

## Make it yours

1. Copy this folder and rename `medomni-example`, `medomni_example` and the `example` dataset and benchmark.
2. Replace the files under `src/medomni_<name>/content/`. Delete the kinds you don't need.
3. Run `medomni plugins --check`, and `pytest tests` in your CI.

| Folder in `content/` | Holds |
|---|---|
| `studio/datasets/example/` | The dataset: how its files are read, its labels, its policy and its task |
| `perception/encoders/wearable-hr-1min-bpm/example-mean/` | The encoder: adapter, model card, Dockerfile and test data |
| `bench/benchmarks/example/` | The benchmark card and its task set |

Never put patient data in a plug-in package. It ships recipes; everyone builds the task from their own copy of the data.
