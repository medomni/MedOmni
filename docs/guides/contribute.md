# Contribute

How changes reach MedOmni, and the rules everyone follows.

## How MedOmni is developed

MedOmni is developed in the open, in the public repository `medomni/MedOmni`.

| Role | Who | How a change lands |
|---|---|---|
| Core contributor | The MedOmni team | Pushes to the repository |
| Contributor | Everyone else | Opens a pull request; the checks run; a core contributor reviews and merges |

## Contributors

1. Create the starting files with the piece's `new` command, fill them in, and run its check command.
2. Open a pull request. The same check runs there, and a core contributor reviews it.
3. Once merged, it ships in the next release under your name.

A contribution changes only extension points: an agent, a dataset, a task or an encoder. For a change to Core or to a contract, such as a new family, open an issue first.

Work that cannot be public goes in a plug-in package instead. See [Plug-ins](../learn/core/plugins.md).

## What you can add

- [Add a task](add-a-task.md): a template and a cohort on a supported dataset.
- [Add a dataset](add-a-dataset.md): a new openly licensed dataset, read by MedOmni's builder.
- [Add an encoder](add-an-encoder.md): a new encoder for an existing family.
- An agent, below.

## Add an agent

For a new scaffold or model.

### Steps

1. Create the agent config and fill it in, as in [Test your agent](test-your-agent.md).

    ```bash
    medomni bench agent new my-agent
    ```

2. Open a pull request adding it as `bench/agents/<name>.yaml`.

### Check

```bash
medomni bench run --agent my-agent.yaml --set medomni-bench/smoke-dummy
```

Every atom task of `medomni-bench/smoke-dummy` must finish with a run and no infrastructure error.

## Rules for everyone

- **Data.** Never commit patient data, labels, per-record outputs from licensed datasets, keys or machine paths.
- **Contracts.** A contract change and its docs change land together.
- **Authors.** Every model card and task template lists its `authors`.
- **Changelog.** A change that users notice adds a line to `CHANGELOG.md`, in the section of the next version.

## Writing styles

Write for the person or agent who will read it.

| Reader | Used for | Style |
|---|---|---|
| A person | Docs, README, release notes, command help | Succinct. Short sentences, easy to read. |
| A coding agent | `AGENTS.md`, briefs, handoffs, logs, ledgers | Complete and honest. Records the details. |

## Core contributors

- **Internal work stays out of the repository.** It lives in a private folder that git ignores.
- **One worktree per agent session.** A session commits only the paths it changed.
- **Decisions are logged** in the roadmap of the release they belong to.

## Commits and releases

A commit subject names the part it changes, then says what the commit does, in the imperative, in 72 characters or fewer:

```text
core: allow the repository under a blocked prefix
```

| Scope | Covers |
|---|---|
| `core` | `src/medomni/core`, `core/` |
| `bench` | `src/medomni/bench`, `bench/` |
| `perception` | `src/medomni/perception`, `perception/` |
| `studio` | `src/medomni/studio`, `studio/` |
| `docs` | `docs/`, `mkdocs.yml`, `README.md` |
| `repo` | Packaging, `release/`, hooks, CI, the root files |

- **Tests** take the scope of what they test. A commit over several parts takes the main part's scope, or is split.
- **Body.** Optional. It says why the change was needed, wrapped at 72 characters, with no internal references.
- **Trailers.** Only `Co-Authored-By`.
- **Merges.** A pull request is squash-merged into one commit. There are no merge commits.
- **Releases.** A release is the tag `vX.Y.Z` on `main`, numbered by semantic versioning. Pushing the tag publishes the package to PyPI and creates the GitHub release. [Development pipeline](../project/development-pipeline.md) has the steps.

## What the checks run

CI runs on every pull request, with no licensed data and no keys:

| Job | Runs |
|---|---|
| `tests` | The unit tests, `medomni dev contracts check`, the data check and the release check |
| `package` | The first run from the installed package, and the [example plug-in](../learn/core/plugins.md#steps) |
| `docs` | The docs build |

Encoder images are not built in CI. A core contributor builds a new encoder's image before merging.

## Before a push

Enable the push guard once per clone:

```bash
git config core.hooksPath release/hooks
```

It refuses a push that brings patient ids, key shapes, a data file outside a `testdata` or `fixtures` folder, or the private folder.

## Where next

- [Developer roadmap](../project/roadmap.md): every page for developers.
- [Design principles](../learn/principles.md): what Core and the extension points are.
- [Plug-ins](../learn/core/plugins.md): ship work that cannot be public.
