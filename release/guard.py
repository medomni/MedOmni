"""The push guard: run by `release/hooks/pre-push` before every push.

A push is refused when a commit it brings

- holds a path under `private/` (the private folder is linked into the checkout and never committed), or
- adds a file version that fails the data check: a patient id, a key shape, or a data file outside its homes.

    git config core.hooksPath release/hooks      # once per clone
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ZERO = "0" * 40
PRIVATE = "private"


def _datacheck():
    spec = importlib.util.spec_from_file_location("datacheck", HERE / "datacheck.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def git(repo, *a) -> str:
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True).stdout


def new_commits(repo, local_sha: str, remote_sha: str, remote: str) -> list[str]:
    """The commits a push brings: those the remote's old value, or (for a new ref) the remote's known refs, lack."""
    known = remote_sha != ZERO and subprocess.run(["git", "cat-file", "-e", f"{remote_sha}^{{commit}}"], cwd=repo).returncode == 0
    args = [local_sha, "--not", remote_sha] if known else [local_sha, "--not", f"--remotes={remote}"]
    return git(repo, "rev-list", *args).split()


def problems(repo, name: str, updates: list[tuple[str, str, str, str]]) -> list[str]:
    dc = _datacheck()
    out = []
    for local_ref, local_sha, _remote_ref, remote_sha in updates:
        if local_sha == ZERO:  # a deletion brings nothing
            continue
        target = git(repo, "rev-parse", f"{local_sha}^{{commit}}").strip()
        commits = new_commits(repo, target, remote_sha, name)
        for c in commits:
            if PRIVATE in git(repo, "ls-tree", "--name-only", c).split("\n"):
                out.append(f"{local_ref}: commit {c[:12]} holds {PRIVATE}/, which is never committed")
        r = dc.check(repo, commits=commits)
        out += [f"{local_ref}: {k} in {p}" for p, k in sorted({(p, k) for p, k, why in r["hits"] if why is None})]
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    name = argv[0]
    repo = git(".", "rev-parse", "--show-toplevel").strip()
    updates = [tuple(line.split()) for line in sys.stdin.read().splitlines() if line.strip()]
    found = problems(repo, name, updates)
    if found:
        print(f"push to {name} refused by the guard (release/guard.py):", file=sys.stderr)
        for p in found[:40]:
            print(f"  {p}", file=sys.stderr)
        if len(found) > 40:
            print(f"  … {len(found) - 40} more", file=sys.stderr)
        print("Fix the cause; don't bypass the hook.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
