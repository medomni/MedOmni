"""The authors' released test cases as tasks. Each is a pickle file, opened in a container by in_image.py, where the authors'
own code writes the input files and words the question."""
import argparse
import json
import shutil
import subprocess
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMON = HERE / "templates/common"
IMAGE = "medomni/hearts-tools:1"
#: what every task's tests need of the authors' code; a task adds its own file and its dataset's
SHARED = ("agents/base/agent.py", "exp/base/__init__.py", "exp/base/base.py", "exp/utils/datatypes.py", "exp/utils/registry.py",
          "utils/__init__.py", "utils/metric.py", "utils/parse_output.py", "utils/work_dir.py")


def build_image():
    """The tests' image, without the tests."""
    with tempfile.TemporaryDirectory() as tmp:
        lines = (COMMON / "tests/Dockerfile").read_text().splitlines()
        (Path(tmp) / "Dockerfile").write_text("\n".join(x for x in lines if not x.startswith("COPY")) + "\n")
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, tmp], check=True, stdout=subprocess.DEVNULL)


def authors(to, dataset, task):
    """The authors' files that score one task, unchanged."""
    for name in (*SHARED, f"exp/{dataset}/base.py", f"exp/{dataset}/utils.py", f"exp/{dataset}/{task}.py"):
        if (code / name).is_file():
            (to / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(code / name, to / name)


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
code = (a.data / "hearts-code").resolve()
about = [{"template": p.parent.name, **tomllib.loads(p.read_text())} for p in sorted((HERE / "templates").glob("*/about.toml"))]
build_image()
files, work = a.out / "files", a.out / "work"
work.mkdir()
(work / "about.json").write_text(json.dumps(about))
mounts = {COMMON / "tests": "/tests", code: "/tests/authors", HERE / "in_image.py": "/in_image.py", work / "about.json": "/about.json", HERE / "vctk": "/vctk",
          **{(a.data / f"hearts-{d}").resolve(): f"/data/{d}" for d in {x["dataset"] for x in about}}}
tests = work / "tests"  # docker needs a place to mount the authors' code in
shutil.copytree(COMMON / "tests", tests, ignore=shutil.ignore_patterns("__pycache__"))
(tests / "authors").mkdir()
mounts = {tests if k == COMMON / "tests" else k: v for k, v in mounts.items()}
files.mkdir()
subprocess.run(["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", *(x for k, v in mounts.items() for x in ("-v", f"{k}:{v}:ro")),
                "-v", f"{files.resolve()}:/out", "-e", "VCTK_DATA_DIR=/vctk", "-w", "/tmp", IMAGE, "python", "-I", "-B", "/in_image.py", a.set], check=True)
cases = json.loads((files / "cases.json").read_text())
(files / "cases.json").unlink()
kinds, keys = {x["template"]: x for x in about}, {}
for name, case in cases.items():
    kind = kinds[case["template"]]
    authors(files / name / "tests/authors", kind["dataset"], kind["task"])
    keys[name] = {**kind, "GT": json.loads((files / name / "tests/key.json").read_text())["GT"]}
(a.out / "cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases.values()))
for kind in about:
    authors(a.out / "score/authors", kind["dataset"], kind["task"])
for name in ("Dockerfile", "replay.py"):
    shutil.copyfile(COMMON / "tests" / name, a.out / "score" / name)
(a.out / "score/keys.json").write_text(json.dumps(keys))
shutil.rmtree(work)
