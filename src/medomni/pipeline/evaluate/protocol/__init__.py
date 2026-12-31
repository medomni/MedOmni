"""Build, run and score any benchmark that has an adapter. The folders and files are in `medomni.pipeline.evaluate.protocol.spec`.

Nothing here imports an adapter. Its two scripts are started as separate programs, so a benchmark's code never runs
inside MedOmni and MedOmni never needs a benchmark's packages.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import medomni
from medomni.pipeline import plugins
from medomni.pipeline.contracts.base import load
from medomni.pipeline.evaluate.protocol.spec import Adapter, AdapterFolder, BuiltFolder
from medomni.pipeline.tasks import TaskError


class ProtocolError(TaskError):
    pass


def adapters() -> dict[str, AdapterFolder]:
    """Every adapter here, by name: `adapters/` of the repository, or of the installed package."""
    root = plugins.home() / "adapters"
    return {p.parent.name: AdapterFolder(p.parent) for p in sorted(root.glob("*/adapter.toml"))}


def split(ref: str) -> tuple[str, str]:
    benchmark, _, set_name = ref.partition("/")
    return benchmark, set_name


def has_adapter(ref: str) -> bool:
    return split(ref)[0] in adapters()


def adapter(ref: str) -> tuple[Adapter, AdapterFolder, str]:
    """The adapter of `<benchmark>/<set>`, its folder, and the set's name."""
    benchmark, set_name = split(ref)
    folder = adapters()[benchmark]
    card = load(folder.card, Adapter)
    if card.name != benchmark:
        raise ProtocolError(f"{folder.card} is named '{card.name}', but its folder is '{benchmark}'")
    if set_name not in card.sets:
        raise ProtocolError(f"{benchmark} has no task set '{set_name}' (it has: {', '.join(card.sets)})")
    return card, folder, set_name


def built(ws, ref: str) -> BuiltFolder:
    from medomni.pipeline import workspace

    benchmark, set_name = split(ref)
    return BuiltFolder(workspace.built_path(ws) / benchmark / set_name)


def start(script: Path, *args, what: str) -> str:
    """Run one adapter script as its own program. It sees its arguments, and no key or MedOmni setting of yours."""
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG", "TMPDIR", "DOCKER_HOST", "XDG_RUNTIME_DIR")}
    env["PYTHONPATH"] = str(Path(medomni.__file__).resolve().parents[1])  # a script may use this MedOmni, such as its parity rules
    p = subprocess.run([sys.executable, "-B", str(script), *map(str, args)], env=env, stdout=subprocess.PIPE, text=True)
    if p.returncode:
        raise ProtocolError(f"{what} failed: {script} ended with code {p.returncode}; its own message is above")
    return p.stdout
