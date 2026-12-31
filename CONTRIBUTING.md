# Contributing to MedOmni

MedOmni is developed in the open, in this repository. Start at the [Developer roadmap](docs/project/roadmap.md), which links to every developer page. [Contribute](docs/guides/contribute.md) says what you can add, and [Development pipeline](docs/project/development-pipeline.md) how a change lands. These are the key rules.

- **How a change lands.** The MedOmni team pushes to the repository. Everyone else opens a pull request; the checks run, and a team member reviews and squash-merges it.
- **What a contribution changes.** A dataset, a task or an encoder. For a change to Core or a contract, open an issue first. Work that cannot be public goes in a plug-in package.
- **Data.** Never commit patient data, labels, per-record outputs from licensed datasets, keys or machine paths.
- **Check before you push.** Run the piece's check command, and enable the push guard: `git config core.hooksPath release/hooks`.
- **Commit subject.** `scope: summary`, imperative, 72 characters or fewer. Scopes: `core`, `pipeline`, `benchmarks`, `datasets`, `tools`, `docs`, `repo`.
- **Commit body.** Optional; it says why, with no internal references.
- **Contracts.** A contract change and its docs change land together.
