"""A rule that the Pipeline never calls protects nobody.

Core 2.1 had the rule "no cloud model on this data" in the Core, with tests, and nothing called it. So a cloud judge on
licensed data passed every check. This test fails as soon as a check has no caller.
"""
import inspect
import re
from pathlib import Path

import medomni
from medomni.pipeline.checks import parity, policy, privacy

MODULES = (privacy, parity, policy)
PIPELINE = Path(medomni.__file__).parent / "pipeline"


def public_functions(module):
    return [n for n, f in vars(module).items() if inspect.isfunction(f) and f.__module__ == module.__name__ and not n.startswith("_")]


def test_every_rule_has_a_caller():
    pipeline = "\n".join(p.read_text(encoding="utf-8") for p in PIPELINE.rglob("*.py") if not {"review", "checks"} & set(p.parts))  # review is optional
    rules = {(m, n) for m in MODULES for n in public_functions(m)}
    called = {(m, n) for m, n in rules if re.search(rf"\b{m.__name__.rsplit('.', 1)[1]}\.{n}\b", pipeline)}
    while True:  # a rule that only another called rule of the Core calls is called too
        sources = [inspect.getsource(getattr(m, n)) for m, n in called]
        more = {(m, n) for m, n in rules - called if any(re.search(rf"\b{n}\(", s) for s in sources)}
        if not more:
            break
        called |= more
    uncalled = sorted(f"{m.__name__.rsplit('.', 1)[1]}.{n}" for m, n in rules - called)
    assert not uncalled, f"nothing in the Pipeline calls {', '.join(uncalled)}"
