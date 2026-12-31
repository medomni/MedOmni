"""The workspace config (U2.7): where your data copies, cache, built tasks, runs and results are.

It is `$MEDOMNI_HOME/workspace.yaml` when `MEDOMNI_HOME` is set, else `~/.medomni/workspace.yaml` (Get started page).
Every path in it is absolute. There is no default data path: a dataset is used only once its path is set.
API keys are never in the config: export them in your shell (R-159).
"""
from __future__ import annotations

import os
from pathlib import Path

ENV = "MEDOMNI_HOME"
FILE = "workspace.yaml"


class WorkspaceError(LookupError):
    pass


def home() -> Path:
    """The workspace folder: `$MEDOMNI_HOME`, else `~/.medomni`."""
    value = os.environ.get(ENV)
    if value:
        p = Path(value)
        if not p.is_absolute():
            raise WorkspaceError(f"{ENV} must be an absolute path, not '{value}'")
        return p
    return Path.home() / ".medomni"


def config_path() -> Path:
    return home() / FILE


def _private_group(gid: int) -> bool:
    """Whether a file's group is the user's own: named after them, with nobody else in it."""
    import grp
    import pwd

    try:
        user, group = pwd.getpwuid(os.getuid()).pw_name, grp.getgrgid(gid)
    except KeyError:  # a user or group this machine has no name for
        return False
    return group.gr_name == user and set(group.gr_mem) <= {user}


def exposed(path: Path) -> bool:
    """Whether other users of this machine can open a folder: its own permissions let them in, and so do those of
    every folder above it. Permissions only; access control lists are not read."""
    if os.name != "posix":
        return False
    path = Path(path).resolve()
    try:
        st = path.stat()
        above = [p.stat() for p in path.parents]
    except OSError:  # it does not exist yet, or a folder above can't be read
        return False
    if st.st_mode & 0o005 and all(p.st_mode & 0o001 for p in above):
        return True
    return bool(st.st_mode & 0o050) and not _private_group(st.st_gid) and all(
        p.st_mode & 0o001 or (p.st_gid == st.st_gid and p.st_mode & 0o010) for p in above)


_warned: set[str] = set()


def _warn_exposed(config, p: Path) -> None:
    """Name, once per command, each workspace folder (or results file) other users can open: built tasks and runs hold patient data."""
    import shlex
    import sys

    cache = getattr(config.cache, "path", config.cache)  # a backend may have no folder
    folders = [p.parent, *(Path(x) for x in (cache, config.tasks, built_path(config), config.runs, config.results) if x)]
    found = []
    for f in dict.fromkeys(folders):
        if str(f) not in _warned and not any(x in f.parents for x in found) and exposed(f):
            found.append(f)
    _warned.update(map(str, folders))
    if found:
        names = " ".join(shlex.quote(str(f)) for f in found)
        print(f"warning: other users of this machine can read your workspace, which may hold patient data. Close it: "
              f"chmod go-rwx {names}", file=sys.stderr)


def load(path: Path | None = None):
    """The workspace config, checked against its contract (`WorkspaceConfig`)."""
    from medomni.pipeline.contracts import WorkspaceConfig, load as load_contract

    p = Path(path) if path is not None else config_path()
    if not p.is_file():
        where = f"set {ENV}, or write ~/.medomni/{FILE}" if path is None and not os.environ.get(ENV) else \
            f"write {p}"
        raise WorkspaceError(f"no workspace config at {p}; {where} (see Get started)")
    config = load_contract(p, WorkspaceConfig)
    if path is None:
        _warn_exposed(config, p)
    return config


DEFAULT = """\
# MedOmni workspace: where your data copies, cache, built tasks, runs and results are. Nothing here is uploaded.
datasets: {{}}
cache: {home}/cache
tasks: {home}/tasks
runs: {home}/runs
results: {home}/results.jsonl
"""


def ensure(stream=None):
    """The workspace config, written with default paths first when there is none. For the commands that write to the
    workspace (connect, build, run), so a first run needs no setup."""
    import sys

    p = config_path()
    if not p.is_file():
        p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        p.write_text(DEFAULT.format(home=p.parent), encoding="utf-8")
        print(f"workspace: wrote {p} with default paths", file=stream or sys.stderr)
    return load()


def built_path(config) -> Path:
    """Where task sets built from adapters are."""
    return Path(config.built) if config.built else Path(config.tasks).parent / "built"


def data_path(config) -> Path:
    """Where open datasets fetched for an adapter are."""
    return Path(config.data) if config.data else Path(config.tasks).parent / "data"


def dataset_path(config, dataset: str) -> Path:
    try:
        return Path(config.datasets[dataset].path)
    except KeyError:
        raise WorkspaceError(f"dataset '{dataset}' is not connected: it has no path in the workspace config "
                             f"(datasets.{dataset}.path). Run `medomni bench data connect {dataset} --path <dir>`") \
            from None
