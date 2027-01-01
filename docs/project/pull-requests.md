# Pull requests

How a piece of work gets checked and merged.

## Who needs one

| You are | What you do |
|---|---|
| On the MedOmni team | Push to the version's branch, `dev/vX.Y.Z` |
| Anyone else | Open a pull request |

The checks run either way.

## Before you open one

1. Keep it to one piece of work.
2. Add the tests and docs that go with it.
3. If users will notice the change, add a line to `CHANGELOG.md`.
4. Run the checks on your machine.

## Open one

1. Fork [medomni/MedOmni](https://github.com/medomni/MedOmni) on GitHub, and clone your fork.
2. Start your branch from the version in development, `dev/vX.Y.Z`. If there is none, start from `main`.
3. Push your branch to your fork.
4. Open the pull request against the branch you started from.

## Rules for every change

- Never commit patient data, labels, keys or machine paths.
- Never commit results from licensed data.
- Change a contract and its docs together.
- List the authors on every encoder card and task template.

Turn on the push guard once. It stops a push that holds patient data or keys:

```bash
git config core.hooksPath release/hooks
```

## Writing styles

Write for the person or agent who will read it.

| Reader | Used for | Style |
|---|---|---|
| A person | Docs, README, release notes, command help | Succinct. Short sentences, easy to read. |
| A coding agent | `AGENTS.md`, briefs, handoffs, logs, ledgers | Complete and honest. Records the details. |

## The checks

| Check | Run it yourself |
|---|---|
| Tests | `uv run pytest` |
| Contract files | `uv run medomni dev contracts check` |
| Data and release rules | `sh release/ci.sh` |
| Docs | `uv run --group docs mkdocs build --strict` |

GitHub also installs the package and runs the first benchmark. No check needs licensed data or a key.

## Review and merge

1. All checks pass.
2. A team member reviews it.
3. They squash it into one commit and merge it.
