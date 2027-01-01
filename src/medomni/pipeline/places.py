"""Where benchmarks and datasets are: the repository, and optionally one private folder on your own machine.

A hospital may not want to publish its benchmark, or even the names of its tables. So it can keep them in a folder of
its own, in the same form, and name that folder in workspace.yaml:

    private: /srv/our-hospital        # holds benchmarks/<name>/ and datasets/<name>/, like the repository

Everything else is the same: the same commands, the same checks, the same scores.
"""
from __future__ import annotations

from pathlib import Path

#: Where each kind is in the repository. The second is 0.3's folder, for a clone that still has packages of its own there.
HUB = {"benchmarks": ("benchmarks",), "datasets": ("datasets", "studio/datasets")}


#: Where each content folder is, and where 0.3 kept it. A plug-in package or a clone laid out
#: the 0.3 way still loads.
MOVED = (("datasets/families", "core/families"), ("datasets", "studio/datasets"), ("benchmarks", "bench/benchmarks"),
         ("examples/agents", "bench/agents"), ("tools/perception", "perception"))


def names(path: str) -> tuple[str, ...]:
    """A path or pattern under a content root as written, then under the folder's other name."""
    for new, old in MOVED:
        for here, there in ((new, old), (old, new)):
            if path == here or path.startswith(here + "/"):
                return path, there + path[len(here):]
    return (path,)


def files(root: Path, pattern: str) -> list[Path]:
    """The files under a content root that match a content kind's pattern, in either layout."""
    return [p for name in names(pattern) for p in sorted(Path(root).glob(name))]


def at(root: Path, path: str) -> Path:
    """One file or folder under a content root, in the layout the root has; the path as written when it has neither."""
    found = [Path(root) / name for name in names(path)]
    return next((p for p in found if p.exists()), found[0])


def root_of(package: Path) -> Path:
    """The content root that holds a dataset package: above `datasets/<name>`, or 0.3's `studio/datasets/<name>`."""
    up = Path(package).parent.parent
    return up.parent if up.name == "studio" else up


def find(kind: str, name: str) -> Path | None:
    """The folder of one benchmark or dataset, or None. A name in both places is an error: nobody could tell which ran."""
    found = [root / kind / name for root in _private() if (root / kind / name).is_dir()]
    found += [home / sub / name for home in _hub() for sub in HUB[kind] if (home / sub / name).is_dir()]
    if len(found) > 1:
        raise ValueError(f"{kind}/{name} is in the repository and in your private folder; rename yours")
    return found[0] if found else None


def roots() -> list[Path]:
    """Every folder that holds `benchmarks/`: your private one, then the repository."""
    return [*_private(), *_hub()]


def _hub() -> list[Path]:
    from medomni.pipeline import plugins

    return [h for h in [plugins.home()] if h]


def _private() -> list[Path]:
    import yaml

    from medomni.pipeline import workspace

    config = workspace.config_path()
    private = (yaml.safe_load(config.read_text(encoding="utf-8")) or {}).get("private") if config.is_file() else None
    return [Path(private)] if private else []
