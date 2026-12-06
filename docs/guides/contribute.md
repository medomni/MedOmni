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

## Core contributors

- **Internal work stays out of the repository.** It lives in a private folder that git ignores.
- **One worktree per agent session.** A session commits only the paths it changed.
- **Decisions are logged** in the roadmap of the release they belong to.

## Not yet decided

- Commit message rules.
- The checks that run before a push.
- Release and tag rules.

## Where next

- [Design principles](../learn/principles.md): what Core and the extension points are.
- [Plug-ins](../learn/core/plugins.md): ship work that cannot be public.
