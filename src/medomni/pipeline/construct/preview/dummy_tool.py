"""`medomni studio dummy`: the dummy-data tool of the preview kind, over `studio/dummy.py`."""
from __future__ import annotations

from ..tools import Preview, Result


class Dummy(Preview):
    name = "dummy"
    summary = "make a dummy raw folder for a dataset package"
    target = "dataset"

    def options(self, p) -> None:
        p.add_argument("--subjects", type=int, help="how many patients to generate (default: 10; with --complete: 60)")
        p.add_argument("--complete", action="store_true",
                       help="whole invented patients, enough of each answer to build every task of the dataset")
        p.add_argument("--seed", type=int, default=0, help="the same seed gives the same files (default: 0)")
        p.add_argument("--level", choices=("physiology", "format"), default="physiology",
                       help="physiology: signals that look like the signal (default); format: values that only pass the family checks")

    def make(self, target, a, ctx) -> Result:
        from pathlib import Path

        from ..dummy import run

        if not a.out:
            return Result("medomni studio dummy: --out is required", code=2)
        a.dataset, a.out = target, Path(a.out)
        return Result(code=run(a))
