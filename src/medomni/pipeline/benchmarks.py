"""Find a benchmark and read its three parts: the facts, the builder and the scorer."""
from __future__ import annotations

import importlib
import inspect
import json
import sys
import tomllib
import types
from pathlib import Path

import yaml
from pydantic import ValidationError

from medomni.core.protocol import Card, Recipe, Scorer, TaskBuilder
from medomni.pipeline.checks.policy import DataPolicy


def card(folder: Path) -> Card:
    """benchmark.toml. A missing or misspelled line stops here, with the name of the line."""
    try:
        Recipe(folder=folder)  # a folder without its three files is no recipe, and says which one is missing
    except ValidationError as e:
        raise ValueError(str(e.errors()[0]["msg"]).removeprefix("Value error, ")) from None
    try:
        return Card.model_validate_json(json.dumps(tomllib.loads((folder / "benchmark.toml").read_text(encoding="utf-8")), default=str))
    except FileNotFoundError:
        raise ValueError(f"{folder.name} has no benchmark.toml") from None
    except UnicodeDecodeError:
        raise ValueError(f"{folder.name}/benchmark.toml is not written in UTF-8; save it as UTF-8") from None
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"{folder.name}/benchmark.toml is not TOML: {e}") from None
    except ValidationError as e:
        raise ValueError(f"{folder.name}/benchmark.toml: " + "; ".join(_line(x) for x in e.errors())) from None


def builder(folder: Path) -> type[TaskBuilder]:
    found = _own(folder, "builder", TaskBuilder)
    if not all(isinstance(getattr(found, part, None), str) for part in ("name", "version")):
        raise ValueError(f"{folder.name}/builder.py: the builder needs a `name` and a `version`, such as name, version = \"my-builder\", \"1\"")
    return found


def scorer(folder: Path) -> type[Scorer]:
    return _own(folder, "score", Scorer)


def policy(package: Path | None) -> DataPolicy | None:
    """A dataset's policy.yaml, or None when nobody has written one."""
    if package is None or not (package / "policy.yaml").is_file():
        return None
    try:
        return DataPolicy.model_validate_json(json.dumps(yaml.safe_load((package / "policy.yaml").read_text(encoding="utf-8")), default=str))
    except (yaml.YAMLError, UnicodeDecodeError) as e:
        raise ValueError(f"datasets/{package.name}/policy.yaml is not YAML in UTF-8: {type(e).__name__}") from None
    except ValidationError as e:
        raise ValueError(f"datasets/{package.name}/policy.yaml: " + "; ".join(_line(x) for x in e.errors())) from None


def _line(error: dict) -> str:
    """One problem of benchmark.toml in plain words: the line, and what is wrong with it. Never the value."""
    where = ".".join(str(x) for x in error["loc"]) or "the file"
    said = {"missing": "is missing", "extra_forbidden": "is not a line of this file; check its spelling"}
    return f"`{where}` {said.get(error['type'], error['msg'])}"


def _own(folder: Path, module: str, base: type) -> type:
    """The one class in <folder>/<module>.py that the benchmark wrote itself. The folder is loaded under a name of its
    own, so that two benchmarks with a `builder.py` never get each other's."""
    name = f"medomni_benchmark_{abs(hash(str(folder.resolve())))}"
    if name not in sys.modules:
        sys.modules[name] = types.ModuleType(name)
        sys.modules[name].__path__ = [str(folder)]
    if not (folder / f"{module}.py").is_file():
        raise ValueError(f"{folder.name} has no {module}.py")
    sys.dont_write_bytecode = True  # a recipe stays as its authors wrote it: no compiled files appear in it
    try:
        loaded = importlib.import_module(f"{name}.{module}")
    except (Exception, SystemExit) as e:  # the file is the authors' code; nothing of the data has been read yet, so its words are safe
        raise ValueError(f"{folder.name}/{module}.py can't be loaded: {type(e).__name__}: {e}") from None
    own = [c for c in vars(loaded).values() if inspect.isclass(c) and issubclass(c, base) and c.__module__.startswith(name)]
    found = [c for c in own if not inspect.isabstract(c)]  # a helper class without the method of its own is fine: it can't be the builder
    if len(found) != 1:
        raise ValueError(f"{folder.name}/{module}.py must have one {base.__name__}, and has {len(found)}")
    return found[0]
