"""Check and build the dummy recipe as another lab would: with its own copy of the recipe and of the data."""
import os
import shutil
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DATASET = "mimic-iv-hosp"


def place(tmp: Path, name: str, data: Path, mistake=None, policy: bool = True):
    """One lab: private/benchmarks/<name>, private/datasets, copies/<dataset>. A mistake changes the lab's recipe. If it
    changes the data, it gets a copy of the data that is made of links, with its own version file."""
    private, copies = tmp / "private", tmp / "copies"
    recipe = private / "benchmarks" / name
    shutil.copytree(HERE / "benchmarks" / name, recipe, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(HERE / "datasets", private / "datasets")
    if not policy:
        (private / "datasets" / DATASET / "policy.yaml").unlink()
    for folder, _, files in os.walk(data):  # the lab's copy: its own folders, a link to each file, and its own version file
        here = copies / DATASET / Path(folder).relative_to(data)
        here.mkdir(parents=True)
        for name in files:
            if name == "CHANGELOG.txt":
                (here / name).write_bytes((Path(folder) / name).read_bytes())
            else:
                (here / name).symlink_to(Path(folder) / name)
    if mistake:
        mistake(recipe, copies / DATASET)
    return recipe, copies


def home(tmp: Path, private: Path) -> None:
    """A workspace that names the private folder."""
    (tmp / "home").mkdir(exist_ok=True)
    (tmp / "home/workspace.yaml").write_text(yaml.safe_dump({"private": str(private)}))
    os.environ["MEDOMNI_HOME"] = str(tmp / "home")


def check(tmp: Path, name: str, data: Path, mistake=None, policy: bool = True):
    """Every rubric a build can decide, for one recipe in two labs."""
    from medomni.pipeline.construct import check as c

    folder, copies = place(tmp / "lab-1", name, data, mistake, policy)
    other, other_copies = place(tmp / "lab-2", name, data, mistake, policy)
    home(tmp, folder.parents[1])
    return c.recipe(folder, "main", copies, elsewhere=(other, other_copies))


def fingerprint(tmp: Path, name: str, data: Path, mistake=None):
    """The fingerprint that a lab gets from a full build, or the reason nothing was built."""
    from medomni.pipeline.construct import task_set as b

    folder, copies = place(tmp / "lab", name, data, mistake)
    home(tmp, folder.parents[1])
    (tmp / "cache").mkdir()
    return b.build(folder, "main", copies, tmp / "cache", tmp / "set")
