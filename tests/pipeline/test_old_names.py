"""Plug-ins written for 0.3 import the shared code by its old names. Each old name is the same module, and changes nothing."""
import json
import subprocess
import sys

CODE = """
import importlib, json, pkgutil, sys
import medomni
names = [m.name for m in pkgutil.walk_packages(medomni.__path__, "medomni.") if not m.name.endswith("__main__")]
olds = {{n: [old + n[len(new):] for old, new in medomni._MOVED.items() if n == new or n.startswith(new + ".")] for n in names}}
moved = [n for n in names if olds[n]]
found = []
{first}
for n in moved:
    importlib.import_module(n)
before = {{n: dict(vars(sys.modules[n])) for n in moved}}
for n in moved:
    for old in olds[n]:
        if importlib.import_module(old) is not sys.modules[n]:
            found.append(old + " is another module")
for n in moved:
    found += [f"{{n}}.{{k}} changed" for k, v in before[n].items() if vars(sys.modules[n]).get(k) is not v]
from medomni.pipeline import loading
if not callable(loading.options):
    found.append("loading.options is no function")
print(json.dumps([len(moved), found]))
"""


def run(first=""):
    out = subprocess.run([sys.executable, "-c", CODE.format(first=first)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_every_old_name_is_the_same_module_and_changes_nothing():
    count, found = run()
    assert count > 30 and found == []


def test_an_old_name_that_comes_first_does_not_hide_a_function():
    assert run("import medomni.core.loading.options")[1] == []


def test_a_program_starts_by_its_old_name():
    """The image of an encoder written for 0.3 starts with `python -m` and an old name."""
    p = subprocess.run([sys.executable, "-m", "medomni.core.contracts.check"], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
