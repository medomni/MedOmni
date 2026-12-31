# MedOmni

<p align="center">
  <img src="docs/assets/logo.png" alt="MedOmni" width="280">
</p>

<p align="center">
  <a href="https://medomni.ai"><img src="https://img.shields.io/badge/docs-medomni.ai-blue" alt="Documentation: medomni.ai"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/licence-Apache--2.0-green" alt="Licence: Apache-2.0"></a>
</p>

### The infrastructure for benchmarking medical intelligence

Licensed medical data can't be shared, so benchmarks made from it can't be shared either. MedOmni shares the recipe instead:

**recipe + your licensed data = the complete tasks**

Anyone who holds the same data gets the same tasks back, and scores from different labs can be compared.

## Overview

| Part | What it is |
|---|---|
| **Core** | The protected foundation: the form of a recipe, and the promises of privacy and parity. |
| **Pipeline** | The path every benchmark takes: construct the tasks, then evaluate an agent on them. |
| **Hub** | `benchmarks/`, one folder per benchmark. Some are designed here, others are converted from published work. |
| **MedOmni-Bench** | Our own benchmark in the Hub, and the example to learn from. |
| **Tools** | Optional extras that a benchmark can run without, such as encoders that read ECGs and images. |

[Harbor](https://github.com/harbor-framework/harbor) runs the agents. MedOmni uses it unchanged.

Anyone can add a benchmark, a dataset or an encoder without changing the Core: by pull request, or as a plug-in package in their own repository. See [Contributing](CONTRIBUTING.md).

## Data use and patient privacy

MedOmni works in a sensitive medical domain, and we respect the data use agreement of every dataset it supports. No patient data ships with MedOmni. You build tasks from generated dummy data, from open datasets such as VitalDB, or from your own licensed copy of a dataset such as MIMIC-IV. What is built from licensed data goes only where the licence allows.

## Install

Python 3.11 or later.

```bash
pip install medomni
```

```bash
medomni bench run --agent stand-in --set medomni-bench/first-run
```

That first run needs no licence, no key and no Docker: it builds three tasks on generated data and runs a stand-in agent on them. [Get started](docs/get-started.md) goes on from there to your own agent and real data. To change MedOmni itself, clone it; see [Contributing](CONTRIBUTING.md).

## Repository

```text
benchmarks/      the Hub: one folder per benchmark
datasets/        one folder per dataset: how to read it, and what its licence allows
tools/           optional tools, such as encoders that read ECGs and images
examples/        files to copy, such as agent settings and a sample plug-in
src/medomni/     the software: core/, pipeline/, tools/
tests/           one folder per part
docs/            the documentation
```

## Documentation

The documentation is at [medomni.ai](https://medomni.ai). To start:

- [Benchmark protocol](docs/learn/core/protocol.md): what a recipe is.
- [Test your agent](docs/guides/test-your-agent.md), [Use the encoders](docs/guides/use-the-encoders.md), [Contribute](docs/guides/contribute.md).
- [Developer roadmap](docs/project/roadmap.md): where to start if you want to build MedOmni.

## Licence

MedOmni's code is under the Apache License 2.0; see [LICENSE](LICENSE). Each encoder, dataset package and task set states its own licence on its card or policy.

## Releases

This is v0.3.3, a beta. [What changed](CHANGELOG.md). Releases are tags on [github.com/medomni/MedOmni](https://github.com/medomni/MedOmni), and each is published on [PyPI](https://pypi.org/project/medomni/). A task's config hash names the MedOmni release, so rebuild tasks after an upgrade before comparing scores.
