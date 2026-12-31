"""`medomni bench parity`: is this the authors' benchmark? Three checks, by rules and with no model.

The rules are the same for every benchmark (`parity_rules.py`). An adapter's `parity.py` is a descendant of them.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from medomni import __version__
from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load
from medomni.pipeline.evaluate.protocol.spec import Built, Compared, Parity, write_json

from . import ProtocolError, adapter, built, start
from .build import resolve, view_of

RULES = Path(__file__).with_name("parity_rules.py")
CHECKS = {"questions": "same questions", "answer_key": "same answer key", "task_scores": "same scores, tasks",
          "benchmark_score": "same scores, benchmark"}  # two levels of one check


def parity(ref: str, ws=None, stream=None) -> int:
    """0 when nothing differs without a reason. What was not possible to compare is printed, and never called a pass."""
    stream = stream or sys.stdout
    os.umask(0o077)
    ws = ws or workspace.load()
    card, folder, set_name = adapter(ref)
    task_set = built(ws, ref)
    if not task_set.card.is_file():
        raise ProtocolError(f"{ref} is not built yet: medomni bench build --set {ref}")
    made = load(task_set.card, Built)
    if made.adapter != card.version:
        raise ProtocolError(f"{ref} was built by version {made.adapter} of the adapter, which is now {card.version}; build it again")
    cache = task_set.root.parent / ".cache"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".parity-", dir=task_set.root.parent) as tmp:
        data, out = view_of(resolve(card, set_name, ws, stream, card.parity), Path(tmp) / "data"), Path(tmp) / "parity.json"
        start(folder.parity if folder.parity.is_file() else RULES, "--data", data, "--built", task_set.root, "--out", out, "--cache", cache, what=f"{ref}: comparing")
        found = load(out, Compared)
    record = Parity(**found.model_dump(), set=ref, adapter=card.version, medomni=__version__, tasks_sha256=made.tasks_sha256)
    write_json(task_set.parity, record)
    checks = {name: getattr(record, name) for name in CHECKS}
    for name, c in checks.items():
        line = c.not_possible or f"{c.same} of {c.compared}" + (f", against {c.against}" if c.against else "")
        print(f"{ref}  {CHECKS[name]:<22} {c.result}: {line}", file=stream)
        for why, n in c.explained.items():
            print(f"    {n} differ: {why}", file=stream)
    failed = [CHECKS[n] for n, c in checks.items() if c.fails]
    left = [CHECKS[n] for n, c in checks.items() if c.not_possible]
    if len(left) == len(checks):
        print(f"{ref}: nothing could be compared with the authors' version", file=stream)
        return 1
    print(f"{ref}: " + (f"differs from the authors' version with no reason given ({'; '.join(failed)})" if failed
                        else "no unexplained difference" + (f"; not possible: {'; '.join(left)}" if left else "")), file=stream)
    return 1 if failed else 0
