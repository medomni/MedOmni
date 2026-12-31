"""`medomni bench`.

Every command the CLI page lists has a slot here.
"""
from __future__ import annotations

import argparse
import sys

def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="medomni bench", description="Run agents on built task sets and score them.")
    sub = ap.add_subparsers(dest="cmd", metavar="<command>")

    data = sub.add_parser("data", help="record where your copy of a dataset is")
    dsub = data.add_subparsers(dest="sub", metavar="<data command>", required=True)
    c = dsub.add_parser("connect", help="record where your copy of a dataset is")
    c.add_argument("dataset", help="a dataset that MedOmni or an adapter names, such as mimic-iv")
    c.add_argument("--path", required=True, metavar="<dir>", help="the folder your copy is in")
    c.add_argument("--version", metavar="<version>", help="which version it is, such as 3.1; adapters ask for one")

    b = sub.add_parser("build", help="build a task set from an adapter and your data")
    b.add_argument("--set", required=True, metavar="<benchmark>/<set>", help="a task set an adapter offers, such as medagentbench/full")
    k = sub.add_parser("check", help="test a built task set with four fixed agents, no model")
    k.add_argument("--set", required=True, metavar="<benchmark>/<set>", help="a task set built from an adapter")
    k.add_argument("--jobs", type=int, metavar="<n>", help="how many atom tasks run at once (default: 4)")

    q = sub.add_parser("parity", help="compare a built task set with the authors' own version, by rules and no model")
    q.add_argument("--set", required=True, metavar="<benchmark>/<set>", help="a task set built from an adapter")

    agent = sub.add_parser("agent", help="write an agent config")
    asub = agent.add_subparsers(dest="sub", metavar="<agent command>", required=True)
    asub.add_parser("new", help="write an agent config to fill in").add_argument("name", help="the agent's name; the file is <name>.yaml")

    r = sub.add_parser("run", help="run an agent on a task set")
    r.add_argument("--agent", required=True, metavar="<name-or-file>", help="an installed agent's name, such as stand-in, or your agent config file")
    r.add_argument("--set", required=True, metavar="<benchmark>/<set>", help="a task set, such as medomni-bench/first-run")
    r.add_argument("--arm", action="append", help="an arm the set lists (default: every arm it lists)")
    r.add_argument("--jobs", type=int, metavar="<n>", help="how many atom tasks run at once, on a set built from an adapter (default: 4)")
    u = sub.add_parser("resume", help="run again the atom tasks of a run that failed on our side")
    u.add_argument("--run", required=True, metavar="<run>", help="the run's name, as `bench run` printed it")
    s = sub.add_parser("score", help="score the runs of a task set")
    s.add_argument("--set", required=True, metavar="<benchmark>/<set>", help="a task set, such as medomni-bench/first-run")
    from medomni.pipeline import cli

    s.add_argument("--agent", metavar="<name>", help="only this agent's runs (default: every agent's)")
    return cli.polish(ap)


def _adapter(a) -> int:
    """A command on a benchmark that has an adapter."""
    from medomni.pipeline.evaluate.protocol import build, parity, run, score
    from medomni.pipeline.contracts.base import ContractError

    try:
        if a.cmd == "resume":
            run.resume(a.run)
            return 0
        if a.cmd == "run":
            if a.arm:
                raise LookupError(f"{a.set} has no arms")
            run.run(a.set, a.agent, a.jobs)
            return 0
        if a.cmd == "build":
            build.build(a.set)
            return 0
        if a.cmd == "parity":
            return parity.parity(a.set)
        if a.cmd == "check":
            return score.check(a.set, a.jobs)
        return score.score(a.set, a.agent)
    except (RuntimeError, LookupError, ContractError, OSError) as e:
        print(e, file=sys.stderr)
        return 1


def group(argv: list[str]) -> int:
    ap = _parser()
    a = ap.parse_args(argv)
    if a.cmd is None:
        ap.print_help()
        return 0
    name = f"{a.cmd} {a.sub}" if getattr(a, "sub", None) else a.cmd
    if a.cmd == "data":
        from medomni.pipeline.evaluate import data

        return data.connect(a.dataset, a.path, version=a.version)
    if a.cmd == "resume":
        return _adapter(a)
    if a.cmd in ("build", "check", "parity", "run", "score"):
        from medomni.pipeline.evaluate import protocol

        if protocol.has_adapter(a.set):
            return _adapter(a)
        if a.cmd in ("build", "check", "parity"):
            print(f"no adapter for {a.set} (there are: {', '.join(protocol.adapters()) or 'none'})", file=sys.stderr)
            return 1
        from medomni.pipeline.evaluate import runs
        from medomni.pipeline.tasks import TaskError as BuildError

        try:
            if a.cmd == "score":
                return runs.score(a.set, agent=a.agent)
            runs.run(a.set, a.agent, a.arm)
            return 0
        except (BuildError, RuntimeError, LookupError, FileNotFoundError) as e:
            print(e, file=sys.stderr)
            return 1
    if a.cmd == "agent":
        from medomni.pipeline.evaluate import agent

        return agent.new_agent(a.name)
