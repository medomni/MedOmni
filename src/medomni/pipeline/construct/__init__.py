"""Construct: from a recipe and your data to tasks that are safe to run. Studio is its name in 0.3 and in the command.

A recipe of the benchmark protocol:
    templates.py     a shared builder: questions with blanks, filled once per case
    task_set.py      build one task set, and stop at the first unsafe task
    check.py         is this a recipe that can be trusted? Every rubric, for any builder
    authors_code.py  run the authors' own code in a closed container

MedOmni-Bench and the tools people use around a build:
    build/           the builder `medomni-v1`. Its files are in benchmarks/medomni-bench/build/
    survey, propose, review, preview, report, assets   one folder per kind of tool (`tools.KINDS`)
"""
from pathlib import Path as _Path

# MedOmni-Bench keeps its builder in its own folder, like every benchmark. `medomni.pipeline.construct.build` is that
# folder, in the repository or in the copy that an installed package holds, so every import of it works as before.
_MEDOMNI = _Path(__file__).resolve().parents[2]
__path__ += [str(p) for p in (_MEDOMNI.parents[1] / "benchmarks/medomni-bench", _MEDOMNI / "_content/benchmarks/medomni-bench")
             if (p / "build/__init__.py").is_file()][:1]
