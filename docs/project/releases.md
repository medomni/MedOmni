# Releases

How to number a version and publish it.

## Pick the number

A version is `X.Y.Z`, such as 0.3.3.

| Raise | When | Example |
|---|---|---|
| **Z**, patch | Fixes and additions. Users' files keep working. | 0.3.0 to 0.3.3 |
| **Y**, minor | Users must change a file or a command. | 0.3 to 0.4 |
| **X**, major | MedOmni promises to stay stable. | 0 to 1 |

Tasks have their own version. See [Tasks](../learn/studio/tasks.md#version).

## Publish it

1. Set the number in `pyproject.toml` and run `uv lock`.
2. Finish the version's section in `CHANGELOG.md`. Say what users must do.
3. Merge the version's branch into `main`, with no merge commit.
4. Push the tag `vX.Y.Z`. This publishes to PyPI and GitHub.
5. Build the docs site and push it. One copy per minor version, the newest first:

    ```bash
    uv run --locked --group docs python release/docs_site.py <empty-folder> 0.4=v0.4.0 0.3=<commit>
    ```

    `/docs/` forwards to the newest version, and the menu at the top of each page leads to the others. A patch release replaces the copy of its minor version. To show a version before its release, give it as `0.4=<commit>:preview`.

## Keep users safe

- A published version never changes. Fix a mistake in the next patch.
- An old command works for one more minor version, and names the new one.
- Files from the previous minor version still load.
