"""`medomni studio dummy <dataset>`: a dummy raw folder for a dataset package, from its own `dataset.yaml` (R-70, R-71).

A thin wrapper over Core's generator (`medomni.pipeline.families.dummy.datasets.make_dataset`), so anyone adding a dataset
package can make dummy data for it, and anyone can reproduce ours from the seed. What to plant comes from the
package's `labels.yaml`, the v1 builder's label format (R-147).
"""
from __future__ import annotations

import sys
from pathlib import Path


def find_package(name: str) -> Path:
    from medomni.pipeline.loading import find_package as core_find

    return core_find(name)


def plants(package: str | Path) -> dict:
    """Core's planting specs from a package's `labels.yaml`: one per `exists` or `value` label; none without the file."""
    from medomni.pipeline.contracts import load
    from medomni.pipeline.families.dummy.datasets import Plant
    from medomni.pipeline.construct.build import where
    from medomni.pipeline.construct.build.contracts import LabelLibrary

    path = where.rules(package) / "labels.yaml"
    if not path.is_file():
        return {}
    return {name: Plant(exists=lab.exists, value=lab.value, from_=lab.from_, to=lab.to, op=lab.op, x=lab.x)
            for name, lab in load(path, LabelLibrary).root.items() if lab.exists or lab.value}


def make(package: str | Path, out: str | Path, **kw):
    """Core's `make_dataset`: with the package's labels planted, or with `complete=True` the package's own whole
    patients, whose ids are ones the package's source rule keeps (its tasks draw on no others)."""
    from medomni.pipeline.families.dummy.datasets import make_dataset

    if kw.get("complete"):
        return make_dataset(package, out, keep=_in_source(package), **kw)
    return make_dataset(package, out, plant=plants(package), **kw)


def _in_source(package: str | Path):
    from medomni.pipeline.construct.build.pool import in_fraction
    from medomni.pipeline.contracts import DatasetConfig, load

    rule = load(Path(package) / "dataset.yaml", DatasetConfig).source
    return None if rule == "all" else lambda s: in_fraction(rule.salt, s, rule.fraction)


COMPLETE_SUBJECTS = 60  # enough of each answer for every n20 cohort of the four packages
FIRST_RUN_SUBJECTS = 60  # enough for every class of an n20 cohort; about 10 seconds a dataset


def connect_dummy(packages: list[Path], ws, stream=None, complete: bool = False) -> None:
    """For each package whose dataset has no copy connected: write dummy data to `<workspace>/dummy/<dataset>/` and
    connect it (R-220). Your own copy is left alone. `complete` writes whole patients to `<dataset>-complete/`, also
    when the connected copy is a smaller dummy one."""
    from medomni.pipeline.evaluate.data import connect
    from medomni.pipeline import workspace
    from medomni.pipeline.families.dummy.datasets import is_complete, is_dummy

    stream = stream or sys.stdout
    for package in packages:
        name = Path(package).name
        have = Path(ws.datasets[name].path) if name in ws.datasets else None
        if have is not None and not (complete and is_dummy(have) and not is_complete(have)):
            continue
        out = workspace.home() / "dummy" / (f"{name}-complete" if complete else name)
        why = "no copy connected" if have is None else "the connected dummy copy is too small for every task"
        print(f"{name}: {why}; writing dummy data (no patient values) to {out}", file=stream)
        d = make(package, out, subjects=COMPLETE_SUBJECTS, complete=True) if complete else make(package, out, subjects=FIRST_RUN_SUBJECTS)
        connect(name, str(d.root), stream)


def add_parser(sub) -> None:
    p = sub.add_parser("dummy", help="make a dummy raw folder for a dataset package",
                       description="Write <out>/raw/ (a data root the package's dataset.yaml can load) and "
                                   "<out>/planted.json (the planted labels and canaries).")
    p.add_argument("dataset", help="a dataset package folder, or a dataset name")
    p.add_argument("--out", required=True, type=Path, help="the folder to write")
    p.add_argument("--subjects", type=int)
    p.add_argument("--complete", action="store_true")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--level", choices=("physiology", "format"), default="physiology",
                   help="physiology: signals that look like the signal (default); format: values that only pass the "
                        "family checks")


def run(a) -> int:
    from medomni.pipeline.contracts import ContractError
    from medomni.pipeline.families.dummy.datasets import DummyError

    try:
        d = make(find_package(a.dataset), a.out, subjects=a.subjects or (COMPLETE_SUBJECTS if a.complete else 10),
                 seed=a.seed, level=a.level, complete=a.complete)
    except (FileNotFoundError, ContractError, DummyError, ValueError) as e:
        print(f"medomni studio dummy: {e}", file=sys.stderr)
        return 2
    n = sum(1 for p in d.root.rglob("*") if p.is_file())
    labels = ", ".join(f"{k} {len(v['positive'])}/{len(d.subjects)}" for k, v in sorted(d.planted["labels"].items()))
    print(f"dummy test data: wrote {n} files for {len(d.subjects)} invented subjects under {d.root}")
    if a.complete:
        print("complete: enough of each answer to build every task of the dataset at n20")
    else:
        print(f"planted labels (positive/subjects): {labels or 'none'}; see {a.out / 'planted.json'}")
    return 0
