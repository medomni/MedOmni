"""`medomni bench build`: your data and an adapter in, one task set out.

The adapter's `cases.py` lists the cases. MedOmni then fills each case into its template, the same way for every
benchmark. Building twice from the same data gives the same files.
"""
from __future__ import annotations

import os
import shutil
import sys
import tempfile
import tomllib
import urllib.request
from collections import Counter
from pathlib import Path

from medomni import __version__
from medomni.pipeline import workspace
from medomni.pipeline.contracts.base import load_lines
from medomni.pipeline.hashing import dir_hash, sha256_file
from medomni.pipeline.evaluate.protocol.spec import (BLANK, COMMON, TASK_PARTS, WITH_BLANKS, Adapter, AdapterFolder, Built, BuiltFolder, Case,
                                   DataNeed, JUDGE_HOST, write_json)

from . import ProtocolError, adapter, built, judge, recipes, start


def _download(need: DataNeed, to: Path, stream) -> Path:
    """An open dataset, fetched once and checked against the adapter's hashes."""
    for d in need.downloads:
        path = to / d.to
        if path.is_file() and sha256_file(path) == d.sha256:
            continue
        print(f"{need.name}: downloading {d.url}", file=stream)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        with urllib.request.urlopen(d.url, timeout=120) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        got = sha256_file(part)
        if got != d.sha256:
            part.unlink()
            raise ProtocolError(f"{need.name}: {d.url} is not the file the adapter was written for (sha256 {got})")
        part.replace(path)
    return to


def resolve(card: Adapter, set_name: str, ws, stream, more=()) -> dict[str, Path]:
    """Each dataset the set needs, at the adapter's version: your connected copy, or an open one fetched here."""
    found, problems = {}, []
    for need in [*card.needs(set_name), *(d for d in more if not d.sets or set_name in d.sets)]:
        mine = ws.datasets.get(need.name)
        if mine is not None and mine.version == need.version:
            found[need.name] = Path(mine.path)
        elif mine is not None and not need.downloads:
            problems.append(f"{need.name}: {card.name} needs version {need.version}; your copy is connected as "
                            f"{mine.version or 'no version'}. Other versions give other cases")
        elif need.downloads:
            found[need.name] = _download(need, workspace.data_path(ws) / need.name / need.version, stream)
        else:
            problems.append(f"{need.name} {need.version} is not connected. {need.get}")
    if problems:
        raise ProtocolError(f"{card.name} can't be built yet:\n  " + "\n  ".join(problems) +
                            "\n  Connect a copy: medomni bench data connect <name> --version <version> --path <folder>")
    return found


class Template:
    """One question: the adapter's common files with this template's own on top."""

    def __init__(self, folder: AdapterFolder, name: str, judge_host: str = ""):
        self.name, self.layers = name, [p for p in (folder.templates / COMMON, folder.templates / name) if p.is_dir()]
        if name == COMMON or not (folder.templates / name).is_dir():
            raise ProtocolError(f"no template '{name}' in {folder.templates}")
        self.text = {f: self._fill_files(self._read(f)) for f in WITH_BLANKS}
        if judge_host:
            self.text["task.toml"] = self.text["task.toml"].replace("{{" + JUDGE_HOST + "}}", judge_host)
        self.blanks = {b for t in self.text.values() for b in BLANK.findall(t)}

    def _read(self, name: str) -> str:
        for layer in reversed(self.layers):
            if (layer / name).is_file():
                return (layer / name).read_text(encoding="utf-8")
        raise ProtocolError(f"template '{self.name}' has no {name}")

    def _fill_files(self, text: str) -> str:
        return BLANK.sub(lambda m: self._read(m[1]).removesuffix("\n") if "." in m[1] else m[0], text)

    def fill(self, case: Case, files: Path, out: Path) -> None:
        """Write one atom task: the template's files, its blanks filled, and the case's own files."""
        if set(case.values) != self.blanks:
            raise ProtocolError(f"{case.task}: the template's blanks are {sorted(self.blanks)}, the case fills {sorted(case.values)}")
        out.mkdir(parents=True)
        for layer in self.layers:
            for part in TASK_PARTS[2:]:
                if (layer / part).is_dir():
                    shutil.copytree(layer / part, out / part, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
        for name, text in self.text.items():
            (out / name).write_text(BLANK.sub(lambda m: case.values[m[1]], text), encoding="utf-8")
        if files.is_dir():
            extra = sorted(p.name for p in files.iterdir() if p.name not in TASK_PARTS)
            clash = sorted(str(p.relative_to(files)) for p in files.rglob("*") if p.is_file() and (out / p.relative_to(files)).exists())
            if extra or clash:
                raise ProtocolError(f"{case.task}: a case may not bring {', '.join(extra + clash)}")
            shutil.copytree(files, out, dirs_exist_ok=True)


def fill_all(folder: AdapterFolder, out: BuiltFolder, judge_host: str = "") -> int:
    """Every case of `cases.jsonl` into its template."""
    cases = load_lines(out.cases, Case)
    if not cases:
        raise ProtocolError(f"{folder.cases} listed no cases")
    twice = [t for t, n in Counter(c.task for c in cases).items() if n > 1]
    if twice:
        raise ProtocolError(f"two cases make the same atom task: {', '.join(twice[:5])}")
    unused = sorted(p.name for p in out.files.iterdir() if p.name not in {c.task for c in cases}) if out.files.is_dir() else []
    if unused:
        raise ProtocolError(f"files for tasks no case names: {', '.join(unused[:5])}")
    templates = {name: Template(folder, name, judge_host) for name in dict.fromkeys(c.template for c in cases)}
    for c in cases:
        templates[c.template].fill(c, out.files / c.task, out.tasks / c.task)
    shutil.rmtree(out.files, ignore_errors=True)
    return len(cases)


def view_of(data: dict[str, Path], view: Path) -> Path:
    """The folder a script gets as --data: the datasets it declared, by name, and no other path."""
    view.mkdir()
    for name, path in data.items():
        (view / name).symlink_to(path)
    return view


def tests_reach(task: Path) -> tuple[str, ...]:
    """The addresses a task's tests could reach, as Harbor would set it up. `*` is all of them."""
    card = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
    tests = card.get("verifier", {})
    own = tests.get("environment", card.get("environment", {}))  # with no environment of its own, it gets the task's
    rule = tests if tests.get("network_mode") else own
    return {"no-network": (), "allowlist": tuple(rule.get("allowed_hosts", ()))}.get(rule.get("network_mode"), ("*",))


def build(ref: str, ws=None, stream=None) -> BuiltFolder:
    """Build a set from its benchmark's folder, or from its adapter when only that has the set."""
    folder = recipes.find(ref)
    if folder is not None:
        return recipes.build(ref, folder, ws, stream)
    ws = ws or workspace.ensure()
    return from_adapter(ref, built(ws, ref), ws, stream)


def from_adapter(ref: str, final: BuiltFolder, ws, stream=None) -> BuiltFolder:
    stream = stream or sys.stdout
    os.umask(0o077)  # built tasks hold licensed data
    card, folder, set_name = adapter(ref)
    by = card.judge_of(set_name)
    judge_host = judge.host(by) if by else ""
    data = resolve(card, set_name, ws, stream)
    final.root.parent.mkdir(parents=True, exist_ok=True)
    cache = final.root.parent / ".cache"  # what an adapter may keep between builds; deleting it only costs time
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=f".{set_name}-", dir=final.root.parent) as tmp:
        view, out = view_of(data, Path(tmp) / "data"), BuiltFolder(Path(tmp) / set_name)
        for d in (out.root, out.tasks, out.shared, out.score):
            d.mkdir()
        print(f"{ref}: listing the cases", file=stream)
        start(folder.cases, "--data", view, "--set", set_name, "--out", out.root, "--cache", cache, what=f"{ref}: listing the cases")
        print(f"{ref}: filling the templates", file=stream)
        n = fill_all(folder, out, judge_host)
        licensed = tuple(d.name for d in card.needs(set_name) if d.licensed)
        online = [t.name for t in sorted(out.tasks.iterdir()) if set(tests_reach(t)) - {judge_host}] if licensed else []
        if online:
            raise ProtocolError(f"the tests of {len(online)} tasks could reach the network with {', '.join(licensed)}, such as {online[0]}'s; give "
                                "[verifier.environment] network_mode = 'no-network', or for an LLM as judge 'allowlist' with "
                                "allowed_hosts = ['{{judge_host}}']")
        shutil.copyfile(folder.score, out.score / "score.py")
        write_json(out.card, Built(benchmark=card.name, set=set_name, adapter=card.version, medomni=__version__,
                                   measure=card.measure, better=card.better,
                                   data={d.name: d.version for d in card.needs(set_name)},
                                   licensed=licensed, judge=by, judge_host=judge_host,
                                   tasks=n, tasks_sha256=dir_hash(out.tasks)))
        old = Path(tmp) / "old"
        if final.root.exists():
            final.root.rename(old)
        out.root.rename(final.root)
    print(f"{ref}: {n} atom tasks in {final.root}", file=stream)
    return final
