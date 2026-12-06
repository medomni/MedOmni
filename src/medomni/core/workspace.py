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


def load(path: Path | None = None):
    """The workspace config, checked against its contract (`WorkspaceConfig`)."""
    from medomni.core.contracts import WorkspaceConfig, load as load_contract

    p = Path(path) if path is not None else config_path()
    if not p.is_file():
        where = f"set {ENV}, or write ~/.medomni/{FILE}" if path is None and not os.environ.get(ENV) else \
            f"write {p}"
        raise WorkspaceError(f"no workspace config at {p}; {where} (see Get started)")
    return load_contract(p, WorkspaceConfig)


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


def dataset_path(config, dataset: str) -> Path:
    try:
        return Path(config.datasets[dataset].path)
    except KeyError:
        raise WorkspaceError(f"dataset '{dataset}' has no path in the workspace config (datasets.{dataset}.path)") \
            from None
