"""`medomni bench data connect`: record where your copy of a dataset is (R-144). Checking a copy against its dataset
package is Studio's (`medomni studio data check`), since packages are the v1 builder's input.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from medomni.pipeline import workspace
from medomni.pipeline.families.dummy.datasets import is_dummy
from medomni.pipeline.loading import dataset_packages, find_package


def _named_by_a_benchmark(dataset: str) -> bool:
    from medomni.pipeline.evaluate import protocol
    from medomni.pipeline.contracts.base import load
    from medomni.pipeline.data import package
    from medomni.pipeline.evaluate.protocol import recipes
    from medomni.pipeline.evaluate.protocol.spec import Adapter

    return any(d.name == dataset for folder in protocol.adapters().values() for d in load(folder.card, Adapter).data) or \
        package(dataset) is not None or dataset in recipes.data_names()


def connect(dataset: str, path: str, stream=None, version: str | None = None) -> int:
    """Record the copy's folder and version in the workspace config, keeping the rest of the file as written."""
    stream = stream or sys.stdout
    raw = Path(path).expanduser()
    if not raw.is_absolute() or not raw.is_dir():
        print(f"{path}: give the full path of a folder that exists" if raw.is_absolute() and not raw.exists() else
              f"{path} is not an absolute path to a folder", file=stream)
        return 1
    try:
        find_package(dataset)
    except FileNotFoundError:
        if _named_by_a_benchmark(dataset):
            return _record(dataset, raw, version, stream)
        print(f"no dataset package '{dataset}' (there are: {', '.join(sorted(p.name for p in dataset_packages()))})", file=stream)
        return 1
    return _record(dataset, raw, version, stream)


def _record(dataset: str, raw: Path, version: str | None, stream) -> int:
    workspace.ensure(stream)
    cfg = workspace.config_path()
    line = f"  {dataset}: {{path: {raw}" + (f", version: '{version}'" if version else "") + "}\n"
    lines = cfg.read_text(encoding="utf-8").splitlines(keepends=True)
    entry = re.compile(rf"^  {re.escape(dataset)}:")
    start = next((i for i, x in enumerate(lines) if re.match(r"^datasets:\s*(\{\s*\})?\s*$", x)), None)
    if start is None:
        lines = ["datasets:\n", line, *lines]
    else:
        lines[start] = "datasets:\n"
        at = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("  ") is False or entry.match(lines[i])),
                  len(lines))
        if at < len(lines) and entry.match(lines[at]):
            lines[at] = line
        else:
            lines.insert(start + 1, line)
    cfg.write_text("".join(lines), encoding="utf-8")
    workspace.load()  # refuse now, not later, if the edit broke the file
    print(f"{dataset}{f' {version}' if version else ''}: {raw}" + (" (dummy test: generated data, no patient)" if is_dummy(raw) else ""),
          file=stream)
    return 0
