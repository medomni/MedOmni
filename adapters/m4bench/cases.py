"""Your MIMIC-IV folder as M4Bench's cases. Each question has one case: the whole database.

DuckDB runs in the task's own image, so this machine needs only Docker. The tables are converted once and kept in the
cache; every set links to them, and each task mounts them read-only.
"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPSTREAM = HERE / "upstream"
IMAGE = "medomni/m4bench-tools:1"
SMALL = ("charlson-raw", "creatinine-baseline-raw", "sirs-24h-raw", "creatinine-baseline")


def tools(step, *args, mounts):
    """One step of in_image.py, in the task's image, with no network."""
    binds = [x for host, box in mounts.items() for x in ("-v", f"{Path(host).resolve()}:{box}")]
    subprocess.run(["docker", "run", "--rm", "--network", "none", *binds, "-v", f"{HERE}:/adapter:ro", IMAGE,
                    "python", "-B", "/adapter/in_image.py", step, *args], check=True)


def build_image():
    with tempfile.TemporaryDirectory() as tmp:
        lines = (HERE / "templates/common/environment/Dockerfile").read_text().splitlines()
        (Path(tmp) / "Dockerfile").write_text("\n".join(x for x in lines if not x.startswith("COPY")) + "\n")
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, tmp], check=True, stdout=subprocess.DEVNULL)


def tables(raw, cache):
    """Every raw table as one Parquet file, then the authors' helper tables. Skips what the cache has."""
    todo = []
    for csv in sorted([*raw.glob("hosp/*.csv.gz"), *raw.glob("icu/*.csv.gz")], key=lambda p: -p.stat().st_size):
        table = f"{csv.parent.name}/{csv.name.removesuffix('.csv.gz')}"
        if not (cache / f"{table}.parquet").is_file():
            (cache / csv.parent.name).mkdir(exist_ok=True)
            todo.append(table)
    if todo:
        print(f"m4bench: converting {len(todo)} tables, once", flush=True)
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(lambda t: tools("parquet", t, mounts={raw: "/raw:ro", cache: "/tables"}), todo))
    if not (cache / "derived").is_dir():
        print("m4bench: making the authors' helper tables, once", flush=True)
        tools("derived", mounts={cache: "/tables"})


def link(source, to):
    to.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(source, to)  # the same file, no second copy, and safe if the cache is deleted
    except OSError:
        shutil.copyfile(source, to)


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
raw = next((p for p in (a.data / "mimic-iv", a.data / "mimic-iv/core") if (p / "hosp").is_dir() and (p / "icu").is_dir()), None)
if raw is None:
    raise SystemExit("m4bench: your mimic-iv folder has no hosp/ and icu/ folders")
build_image()
tables(raw, a.cache)
for schema in ("hosp", "icu"):
    for f in (a.cache / schema).glob("*.parquet"):
        link(f, a.out / "shared" / schema / f.name)
names = sorted(p.parent.name.removeprefix("mimic-") for p in UPSTREAM.glob("benchmark/tasks/*/mimic-*/task.toml"))
names = [n for n in names if a.set != "small" or n in SMALL]
work = a.out / "work"
work.mkdir()
tools("tasks", *names, mounts={a.cache: "/m4_data/parquet/mimic-iv:ro", work: "/out"})
with open(a.out / "cases.jsonl", "w") as cases:
    for n in names:
        cases.write(json.dumps({"template": n, "case": "mimic-iv"}) + "\n")
        files = a.out / "files" / f"{n}-mimic-iv"
        shutil.copytree(work / n / "task", files)
        for t in json.loads((work / n / "helpers.json").read_text()):  # only the tables this question may use
            link(a.cache / "derived" / f"{t}.parquet", a.out / "shared/derived" / n / f"{t}.parquet")
shutil.rmtree(work)
