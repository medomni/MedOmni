"""The `medomni` command: lazy help, version, project commands."""
import subprocess
import sys
import time
from importlib.metadata import version
from pathlib import Path

import pytest

MEDOMNI = Path(sys.executable).parent / "medomni"
LISTED = ("plugins", "cache", "dev", "bench", "perception", "studio")  # `contracts` is under `dev` (R-225)
NOT_IMPORTED = ("medomni.pipeline.evaluate", "medomni.tools.perception", "medomni.pipeline.construct", "pandas", "pyarrow")

PROBE = """
import sys
from medomni.pipeline.cli import main
rc = main(sys.argv[1:])
heavy = sorted(m for m in sys.modules if m.split('.')[0] in ('pandas', 'pyarrow')
               or m.startswith(('medomni.pipeline.evaluate', 'medomni.tools.perception', 'medomni.pipeline.construct')))
print('IMPORTED', ' '.join(heavy) or '-', file=sys.stderr)
sys.exit(rc)
"""


def run(*args, probe=False):
    cmd = [sys.executable, "-c", PROBE, *args] if probe else [str(MEDOMNI), *args]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=Path(__file__).resolve().parents[2])


def test_script_is_installed():
    assert MEDOMNI.exists(), "run `uv sync`: the medomni script is missing"


def test_help_lists_commands():
    r = run("--help")
    assert r.returncode == 0, r.stderr
    for name in LISTED:
        assert f"  {name} " in r.stdout, name


def test_help_imports_no_project():
    r = run("--help", probe=True)
    assert r.returncode == 0, r.stderr
    assert "IMPORTED -" in r.stderr, r.stderr


def test_help_is_fast():
    def best(args):
        times = []
        for _ in range(3):
            t = time.perf_counter()
            subprocess.run([sys.executable, *args], capture_output=True, check=True)
            times.append(time.perf_counter() - t)
        return min(times)

    bare = best(["-c", "pass"])
    full = best(["-c", "from medomni.pipeline.cli import main; main(['--help'])"])
    assert full - bare < 0.2, f"--help adds {full - bare:.3f} s to interpreter start"


def test_version():
    r = run("--version")
    assert r.returncode == 0 and r.stdout.strip() == f"medomni {version('medomni')}"


@pytest.mark.parametrize("project", ["bench", "perception", "studio"])
def test_project_command_runs(project):
    r = run(project)
    assert r.returncode == 0, r.stderr
    assert f"usage: medomni {project}" in r.stdout
    expected = {"bench": "<command>", "perception": "<command>", "studio": "dummy"}[project]
    assert expected in r.stdout


def test_bench_commands_need_a_workspace_or_a_real_set():
    r = run("bench", "score", "--set", "x/y")
    assert r.returncode == 1 and "workspace" in r.stderr


def test_cache_build_needs_a_workspace():
    r = run("cache", "build", "dummy-mimic")
    assert r.returncode == 2 and "no workspace config" in r.stderr


def test_contracts_check_runs():
    r = run("contracts", "check")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "files pass" in r.stdout


def test_unknown_command():
    r = run("nope")
    assert r.returncode == 2 and "unknown command 'nope'" in r.stderr


def test_developer_commands_are_under_dev():
    r = run("--help")
    assert "  contracts " not in r.stdout
    r = run("dev", "--help")
    assert r.returncode == 0 and all(f"  {n}" in r.stdout for n in ("contracts", "cache", "perception", "studio"))
    user, dev = run("studio", "--help").stdout, run("dev", "studio", "--help").stdout
    assert " audit " not in user and " preview " in user
    assert " audit " in dev and " preview " not in dev


def test_a_developer_command_still_runs_by_its_old_name_and_says_where_it_lives():
    old, new = run("contracts", "check", "families"), run("dev", "contracts", "check", "families")
    assert old.returncode == new.returncode == 0 and old.stdout == new.stdout
    assert "medomni dev contracts" in old.stderr and "note:" not in new.stderr


@pytest.mark.parametrize("dev", [False, True])
def test_every_command_and_option_has_help(dev, monkeypatch):
    """R-226: each command describes itself, and each argument says what it takes."""
    import argparse

    from medomni.pipeline.evaluate.cli import _parser as bench
    from medomni.pipeline import cli
    from medomni.tools.perception.cli import _parser as perception
    from medomni.pipeline.construct import cli as studio, tools

    monkeypatch.setattr(cli, "DEV", dev)
    found = tools.found()
    loaded = {name: tools.load(target, name) for name, target in found.targets.items()}

    def gaps(parser, path):
        for a in parser._actions:
            if isinstance(a, argparse._SubParsersAction):
                listed = {c.dest for c in a._choices_actions}
                for name, sub in a.choices.items():
                    if name in listed:
                        if not sub.description:
                            yield f"{path} {name}: no description"
                        yield from gaps(sub, f"{path} {name}")
            elif not isinstance(a, argparse._HelpAction) and not a.help:
                yield f"{path}: {'/'.join(a.option_strings) or a.dest} has no help"

    parsers = {"bench": bench(), "perception": perception(), "studio": studio._parser(loaded)}
    assert [g for name, p in parsers.items() for g in gaps(p, name)] == []
