"""The `medomni` command.

`medomni --help` reads command names from entry-point metadata and imports no project. A project's code is imported
only when its command runs.
"""
from __future__ import annotations

import sys

from medomni.pipeline import plugins

USAGE = "usage: medomni [--help] [--version] <command> [<args>]"

# One-line help for built-in commands, so that --help needs no import.
HELP = {
    "plugins": "List the installed plug-in packages and what each adds.",
    "contracts": "Validate the contract files.",
    "cache": "Load a dataset's event table into the cache.",
    "dev": "Checks and tools for developing MedOmni.",
    "bench": "Run agents on built task sets and score them.",
    "perception": "Pull and run encoders; the gateway.",
    "studio": "Build tasks, and look at your data and runs.",
}


# Developer commands live under `medomni dev <command> ...` (R-225). A project marks its own with `shown()` and `moved()`.
DEV = False
DEV_ONLY = ("contracts",)  # Core commands that are developer commands as a whole


def shown(text: str, dev: bool = False) -> dict:
    """`help=` for a sub-command's parser: listed in the help of the side it belongs to, still parsed on the other."""
    return {"description": _sentence(text), **({"help": text} if dev == DEV else {})}


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")


def polish(parser):
    """Finish a command's help (R-226): every sub-command describes itself with its one-line help, every value is
    shown as `<name>`, and the headings say `commands` and `arguments`."""
    import argparse

    commands = False
    for a in parser._actions:
        if isinstance(a, argparse._SubParsersAction):
            commands = True
            helps = {c.dest: c.help for c in a._choices_actions}
            for name, sub in a.choices.items():
                if not sub.description and helps.get(name):
                    sub.description = _sentence(helps[name])
                polish(sub)
        elif a.metavar is None and a.nargs != 0 and not a.choices:
            a.metavar = f"<{a.dest.replace('_', '-')}>"
    parser._positionals.title = "commands" if commands else "arguments"
    return parser


def moved(command: str) -> None:
    """A developer command run by its old name: it still runs, and says where it lives now."""
    if not DEV:
        print(f"note: `medomni {command}` is a developer command; its name is now `medomni dev {command}`", file=sys.stderr)


def _version() -> str:
    from medomni import __version__

    return __version__


def _help(commands: plugins.Resolved) -> str:
    lines = [USAGE, "", f"MedOmni {_version()}", "", "Shared:"]
    lines += [f"  {n:<12} {HELP[n]}" for n in plugins.CORE_COMMANDS if n not in (*DEV_ONLY, "dev")]
    builtin = [n for n, p in commands.pieces.items() if p.builtin]
    extra = [n for n, p in commands.pieces.items() if not p.builtin]
    if builtin:
        lines += ["", "Commands:"]
        lines += [f"  {n:<12} {HELP.get(n, '')}".rstrip() for n in builtin]
    if extra:
        lines += ["", "Plug-in commands:"]
        lines += [f"  {n:<12} from {commands.pieces[n].package}" for n in sorted(extra)]
    lines += ["", "Developers:", f"  {'dev':<12} {HELP['dev']}"]
    lines += ["", "Run `medomni <command> --help` for a command's options."]
    return "\n".join(lines)


def _dev_help(commands: plugins.Resolved) -> str:
    names = [*DEV_ONLY, "cache", *(n for n, p in commands.pieces.items() if p.builtin and n != "bench")]
    return "\n".join(["usage: medomni dev <command> [<args>]", "", HELP["dev"], "", "Commands:",
                      *(f"  {n}" for n in names), "", "Run `medomni dev <command> --help` for its developer commands."])


def _report(commands: plugins.Resolved) -> None:
    for w in commands.warnings:
        plugins.warn(w)
    for piece, msg in commands.errors:
        print(f"error: {msg}", file=sys.stderr)


def _list_content(failed: int) -> int:
    """List each plug-in folder's pieces by kind, checked against their contracts. Returns the updated failure count."""
    from medomni.pipeline.contracts.check import results  # pydantic is imported only here

    roots, bad = plugins.roots(plugins.home())
    kinds = plugins.content(roots)
    errors: dict[plugins.Content, list[str]] = {}
    for piece, msg in (e for r in kinds.values() for e in r.errors):
        errors.setdefault(piece, []).append(msg)
    pieces = sorted({*(p for r in kinds.values() for p in r.pieces.values()), *errors},
                    key=lambda p: (p.package, p.kind, p.name))
    by_path = {p.path: p for p in pieces}
    for r in results([(pkg, root) for pkg, root in roots if pkg != plugins.BUILTIN]):  # the repository: contracts check
        if r.error is None:
            continue
        piece = next((by_path[d] for d in (r.path, *r.path.parents) if d in by_path), None)
        if piece is not None:  # the most specific piece holding the file
            errors.setdefault(piece, []).append(r.error)
        else:  # a file in a plug-in folder that belongs to no piece
            failed += 1
            print(f"  error: {r.error}")
    folders = {(f.package, f.path) for f in plugins.folders() if f.path is not None}
    if folders or bad:
        print(plugins.PLUGINS)
    for package, path in sorted(folders):
        print(f"  {package}  {path}")
        for p in (p for p in pieces if p.package == package):
            msgs = errors.get(p, [])
            failed += bool(msgs)
            print(f"    {p.kind[:-1]:<9} {p.full_name:<40} " + ("ok" if not msgs else "error: " + "; ".join(msgs)))
    for f in bad:
        failed += 1
        print(f"  {f.package}  error: {f.error}")
    # a built-in piece that clashes with a plug-in piece is not loaded either
    for p in (p for p in errors if p.builtin):
        failed += 1
        print(f"  {p.full_name:<40} error: " + "; ".join(errors[p]))
    return failed


def cmd_plugins(argv: list[str]) -> int:
    """List every installed piece, with any errors: Python pieces are imported, content is checked."""
    if argv and argv[0] in ("-h", "--help"):
        print("usage: medomni plugins [--check]\n\n" + HELP["plugins"]
              + "\n\n  --check  also run the testing kit on what they add: contracts, datasets and encoders")
        return 0
    if argv not in ([], ["--check"]):
        print("usage: medomni plugins [--check]", file=sys.stderr)
        return 2
    failed = 0
    for group in plugins.GROUPS:
        r = plugins.resolve(group)
        for w in r.warnings:
            plugins.warn(w)
        rows = []
        for name, piece in sorted(r.pieces.items()):
            try:
                piece.load()
                rows.append(f"  {piece.full_name:<40} ok")
            except plugins.PluginError as e:  # import errors are listed, never raised
                failed += 1
                rows.append(f"  {piece.full_name:<40} error: {e}")
        for piece, msg in r.errors:
            failed += 1
            rows.append(f"  {piece.full_name:<40} error: {msg}")
        if rows:
            print(group)
            print("\n".join(rows))
    failed = _list_content(failed)
    if argv:
        from medomni.pipeline.testing import run_checks

        print("checks")
        for r in run_checks():
            failed += not r.ok
            print(f"  {r.name:<40} " + ("ok" if r.ok else "error: " + r.message.replace("\n", "\n    ")))
    return 1 if failed else 0


def cmd_contracts(argv: list[str]) -> int:
    from medomni.pipeline.contracts.check import main as check_main  # pydantic is imported only here

    return check_main(argv)


def cmd_cache(argv: list[str]) -> int:
    from medomni.pipeline.cache.commands import main as cache_main

    return cache_main(argv)


CORE = {
    "plugins": cmd_plugins,
    "contracts": cmd_contracts,
    "cache": cmd_cache,
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        commands = plugins.resolve(plugins.COMMANDS)
        _report(commands)
        print(_help(commands))
        return 0
    if argv[0] == "--version":
        print(f"medomni {_version()}")
        return 0
    if argv[0] == "dev":
        global DEV
        if len(argv) == 1 or argv[1] in ("-h", "--help"):
            print(_dev_help(plugins.resolve(plugins.COMMANDS)))
            return 0
        DEV, argv = True, argv[1:]
    name, rest = argv[0], argv[1:]
    if name == "dev":
        print(f"medomni: unknown command 'dev dev'\n{USAGE}", file=sys.stderr)
        return 2
    if name in DEV_ONLY:
        moved(name)
    if name in CORE:
        return CORE[name](rest)
    commands = plugins.resolve(plugins.COMMANDS)
    _report(commands)
    piece = commands.pieces.get(name)
    if piece is None:
        print(f"medomni: unknown command '{name}'\n{USAGE}", file=sys.stderr)
        return 2
    try:
        run = piece.load()
    except plugins.PluginError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return int(run(rest) or 0)


if __name__ == "__main__":
    sys.exit(main())
