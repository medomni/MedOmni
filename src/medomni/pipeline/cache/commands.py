"""`medomni cache build|status|gc`, on the workspace's cache backend."""
from __future__ import annotations

import argparse
import sys

from . import CacheError, of


def _mib(n: int) -> str:
    return f"{n / (1 << 20):.1f} MiB"


def _feature(cache, name: str):
    f = getattr(cache, name, None)
    if f is None:
        raise CacheError(f"the '{cache.name}' cache backend has no `{name}`")
    return f


def cmd_build(a) -> int:
    from medomni.pipeline import loading, workspace

    cfg = workspace.load()
    package = loading.find_package(a.dataset)
    raw = workspace.dataset_path(cfg, package.name)
    result, created = loading.build(package, raw, of(cfg))
    state = "built" if created else "already in the cache"
    print(f"{result.name}: {state}; {result.rows.get('events', 0)} events")
    return 0


def cmd_status(a) -> int:
    from medomni.pipeline import workspace

    cache = of(workspace.load())
    s = _feature(cache, "status")()
    print(f"cache: {cache.name} at {s['where']}")
    if not s["rows"] and not s["unfinished"]:
        print("no results")
        return 0
    print(f"  {'dataset':<16} {'step':<24} {'results':>7} {'size':>12} {'in use':>7}")
    for dataset, step, n, b, used in s["rows"]:
        print(f"  {dataset:<16} {step:<24} {n:>7} {_mib(b):>12} {used:>7}")
    if s["unfinished"]:
        print(f"  {s['unfinished']} unfinished folder(s); `medomni dev cache gc` removes them")
    return 0


def cmd_gc(a) -> int:
    from medomni.pipeline import workspace

    cache = of(workspace.load())
    doomed = _feature(cache, "gc")(dry_run=a.dry_run)
    for d, why in doomed:
        print(f"{'would remove' if a.dry_run else 'removed'}  {d}  ({why})")
    print(f"{len(doomed)} folder(s) {'to remove' if a.dry_run else 'removed'}")
    return 0


def main(argv: list[str]) -> int:
    from medomni.pipeline import cli

    ap = argparse.ArgumentParser(prog="medomni dev cache" if cli.DEV else "medomni cache",
                                 description="List and clean the cache." if cli.DEV else "Load a dataset's event table into the cache.")
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="<command>")
    b = sub.add_parser("build", **cli.shown("load a dataset's event table into the cache"))
    b.add_argument("dataset", help="a connected dataset")
    sub.add_parser("status", **cli.shown("results per dataset and step, with size and whether a current step uses them", dev=True))
    g = sub.add_parser("gc", **cli.shown("remove results no current step uses, and unfinished folders", dev=True))
    g.add_argument("--dry-run", action="store_true", help="list what would be removed, and remove nothing")
    cli.polish(ap)
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return int(e.code or 0)
    from medomni.pipeline.contracts import ContractError
    from medomni.pipeline.loading import LoadError
    from medomni.pipeline.workspace import WorkspaceError

    if a.cmd in ("status", "gc"):
        cli.moved(f"cache {a.cmd}")
    except_types = (WorkspaceError, ContractError, FileNotFoundError, LoadError, CacheError)
    try:
        return {"build": cmd_build, "status": cmd_status, "gc": cmd_gc}[a.cmd](a)
    except except_types as e:
        print(f"medomni cache {a.cmd}: {e}", file=sys.stderr)
        return 2
