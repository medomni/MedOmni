# AGENTS.md

Key rules for coding agents working in this repository. The full rules are in the [Development pipeline](docs/project/development-pipeline.md) pages.

- **Data.** Never commit patient data, labels, per-record outputs from licensed datasets, keys or machine paths.
- **Private folder.** Internal work goes in `private/`, which git ignores. Never commit it, and never copy from it into the repository.
- **One worktree per session.** Commit only the paths you changed.
- **Commit subject.** `scope: summary`, imperative, 72 characters or fewer. Scopes: `core`, `bench`, `perception`, `studio`, `docs`, `repo`.
- **Commit body.** Optional; it says why, with no internal references. The only trailer is `Co-Authored-By`.
- **No merge commits.** Work goes straight onto the release branch; pull requests are squash-merged.
- **Contracts.** A contract change and its docs change land together.
- **Decisions.** Log each design decision in the roadmap of the release it belongs to.
- **Terms.** Use the names in [Concepts](docs/learn/concepts.md), in code, docs and messages.

## Writing

Before you write, ask who will read it.

- **A person** (docs, README, release notes, command help): be succinct. Use short sentences and everyday words. Put the point first.
- **A coding agent** (`AGENTS.md`, briefs, handoffs, logs, ledgers): be complete and honest. Record the details, including what failed and what was not checked.

## Read first

Every developer page is linked from the [Developer roadmap](docs/project/roadmap.md). Read before changing anything: [Design principles](docs/learn/principles.md), [Architecture](docs/learn/architecture.md) and the [Reference](docs/reference/tasks.md) of the contract you touch.
