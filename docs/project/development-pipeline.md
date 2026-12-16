# Development pipeline

How the MedOmni team makes a new version, from plan to release. Use it to start a version, or to take over one that someone else started.

## How a version is built

1. **Plan.** Write down what must be true at release.
2. **Build.** Work on the branch `dev/vX.Y.Z`, in stages. Each stage ends with a check it must pass.
3. **Test.** Give a new user only the docs. Fix what stops them. See [how a scenario is tested](product-plan.md#how-a-scenario-is-tested).
4. **Release.** Publish to PyPI, GitHub and the docs site.

## Where things are

| What | Where |
|---|---|
| Code and docs | [medomni/MedOmni](https://github.com/medomni/MedOmni) |
| Plans and decisions | `private/docs/roadmaps/`, one folder per version |
| New-user tests | `medomni/medomni-user-test` |
| Docs site | [medomni/medomni.github.io](https://github.com/medomni/medomni.github.io) |

## Take over a version

1. Get access to the public and the private repository.
2. Open the version's `roadmaps/overview.md` in the plans folder. Its stage table shows what is done.
3. Continue from the first stage that is not done.

## Release a version

1. Check that every test passes on the branch.
2. Set the version number in `pyproject.toml`, run `uv lock`, and finish the version's section in `CHANGELOG.md`.
3. Merge the branch into `main`.
4. Push the tag `vX.Y.Z`. This publishes to PyPI and GitHub.
5. Build the docs site and push it.

[Contribute](../guides/contribute.md) has the rules for commits and the checks to run.
