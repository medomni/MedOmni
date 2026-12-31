"""What a package's `hooks/dummy.py` writes a complete dummy copy with: tables, and answers spread over the subjects."""
from __future__ import annotations

import csv
import gzip
from pathlib import Path


def write_table(path: str | Path, rows: list[dict], columns: list[str] | None = None) -> None:
    """A csv table (gzip when the name ends in `.gz`). `columns` is needed only when there may be no rows."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = columns or list(dict.fromkeys(k for r in rows for k in r))
    opener = (lambda: gzip.open(path, "wt", newline="", encoding="utf-8")) if path.suffix == ".gz" else \
             (lambda: open(path, "w", newline="", encoding="utf-8"))
    with opener() as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(rows)


def spread(g, n: int, classes: int = 2) -> list[int]:
    """One class for each of `n` subjects: as many of each class as `n` allows, in an order drawn from `g`."""
    return [int(x) % classes for x in g.permutation(n)]


def between(g, low: float, high: float, digits: int = 1) -> float:
    return round(float(g.uniform(low, high)), digits)
