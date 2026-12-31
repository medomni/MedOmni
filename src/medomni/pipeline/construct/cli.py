"""`medomni studio`: `task` and `data` (building tasks, R-142), every tool's command, found through `tools.found()`, and
`check <tool>`."""
from __future__ import annotations

import argparse
import sys


# What a tool's argument means, when the tool does not say
TARGETS = {"dataset": "a dataset name", "template": "a task template's id, <dataset>_<name>", "family": "a family id",
           "encoder": "<family>__<encoder>", "set": "<benchmark>/<set>", "pair": "<template>@<cohort>"}


def _parser(loaded: dict) -> argparse.ArgumentParser:
    from medomni.pipeline import cli

    ap = argparse.ArgumentParser(prog="medomni dev studio" if cli.DEV else "medomni studio",
                                 description="The tools for developing and releasing tasks: propose, review, report, assets."
                                 if cli.DEV else "Build tasks, and look at your data and runs.")
    sub = ap.add_subparsers(dest="cmd", metavar="<command>")
    task = sub.add_parser("task", help="check every pinned task for a release" if cli.DEV else "write, build and check tasks")
    tsub = task.add_subparsers(dest="sub", metavar="<task command>", required=True)
    n = tsub.add_parser("new", help="write a task template and an n20 cohort to fill in")
    n.add_argument("template", help="a name for the task; its id is <dataset>_<template>")
    n.add_argument("--dataset", required=True, help="the dataset it is built on")
    b = tsub.add_parser("build", help="build a pair, or rebuild a published set with the builder it names")
    b.add_argument("pair", nargs="?", metavar="<template>@<cohort>", help="one task")
    b.add_argument("--set", metavar="<benchmark>/<set>", help="every task of a task set")
    b.add_argument("--arm", action="append", help="an arm the set lists (default: every arm it lists)")
    k = tsub.add_parser("check", help="check a pair, every pair a set pins, or every pinned pair for a release")
    k.add_argument("pair", nargs="?", metavar="<template>@<cohort>", help="one task")
    k.add_argument("--set", metavar="<benchmark>/<set>", help="every task of a task set")
    k.add_argument("--release", action="store_true",
                   help="every pinned pair in every set (MedOmni releases)" if cli.DEV else argparse.SUPPRESS)
    data = sub.add_parser("data", **cli.shown("check your copy of a dataset against its package; write a new dataset package"))
    dsub = data.add_subparsers(dest="sub", metavar="<data command>", required=True)
    dsub.add_parser("check", help="check your copy against its dataset package").add_argument("dataset", help="a connected dataset")
    dsub.add_parser("new", help="write a dataset package to fill in").add_argument("dataset", help="an id for the new dataset")
    for name, tool in sorted(loaded.items()):
        p = sub.add_parser(name, **cli.shown(tool.summary, dev=tool.dev))
        if tool.target:
            p.add_argument("target", metavar=f"<{tool.target}>", help=tool.target_help or TARGETS.get(tool.target))
        p.add_argument("--out", metavar="<dir>", help="write here instead of the tool's folder in the workspace")
        tool.options(p)
    c = sub.add_parser("check", **cli.shown("check a tool against its kind's interface", dev=True))
    c.add_argument("tool", metavar="<tool>", help="a tool's command name")
    return cli.polish(ap)


def group(argv: list[str]) -> int:
    from medomni.pipeline import plugins
    from medomni.pipeline.contracts import ContractError
    from medomni.pipeline.workspace import WorkspaceError

    from . import tools

    found = tools.found()
    loaded, errors = {}, list(found.errors)
    for name, target in found.targets.items():
        try:
            loaded[name] = tools.load(target, name)
        except plugins.PluginError as e:
            errors.append(str(e))
    ap = _parser(loaded)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0)
    if a.cmd is None:
        ap.print_help()
        return 0
    from medomni.pipeline import cli

    if a.cmd == "check" or (a.cmd == "task" and a.sub == "check" and a.release) or getattr(loaded.get(a.cmd), "dev", False):
        cli.moved(f"studio {a.cmd}" + (" check --release" if a.cmd == "task" else ""))
    if a.cmd == "check":
        return _check(a.tool, found, loaded, errors)
    if a.cmd == "task":
        from . import task

        try:
            return {"new": lambda: task.new(a.template, a.dataset), "build": lambda: task.build(a.pair, a.set, a.arm),
                    "check": lambda: task.check(a.pair, a.set, a.release)}[a.sub]()
        except (WorkspaceError, ContractError, ValueError) as e:  # a LoadError is a ValueError
            print(f"medomni studio task {a.sub}: {e}", file=sys.stderr)
            return 2
    if a.cmd == "data":
        from . import data

        return {"check": lambda: data.check(a.dataset), "new": lambda: data.new(a.dataset)}[a.sub]()
    for e in errors:
        print(f"medomni studio: {e}", file=sys.stderr)
    try:
        return loaded[a.cmd].run(a, tools.Context())
    except (tools.ToolError, WorkspaceError, ContractError) as e:
        print(f"medomni studio {a.cmd}: {e}", file=sys.stderr)
        return 2


def _check(name: str, found, loaded: dict, errors: list[str]) -> int:
    from . import tools

    if name not in loaded:
        print(f"no tool '{name}' ({', '.join(sorted(loaded))})" if name not in found.targets else
              f"{name}: cannot be loaded: {next((e for e in errors if found.targets[name] in e), errors)}", file=sys.stderr)
        return 1
    problems = tools.problems(loaded[name], name)
    for p in problems:
        print(f"  {name}: {p}")
    print(f"{name}: {'ok' if not problems else f'{len(problems)} problem(s)'} ({loaded[name].kind})")
    return 1 if problems else 0
