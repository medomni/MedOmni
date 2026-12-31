"""The open MIMIC-IV demo as CodeClinic's questions, made by the authors' own scripts in a container (in_image.py)."""
import argparse
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGE = "medomni/codeclinic-tools:1"


def build_image():
    """The tests' image, without the tests."""
    with tempfile.TemporaryDirectory() as tmp:
        lines = (HERE / "templates/common/tests/Dockerfile").read_text().splitlines()
        (Path(tmp) / "Dockerfile").write_text("\n".join(x for x in lines if not x.startswith("COPY")) + "\n")
        subprocess.run(["docker", "build", "-q", "-t", IMAGE, tmp], check=True, stdout=subprocess.DEVNULL)


def in_image(script, *args, data, more):
    """One script of this adapter in the image, with no network. The downloads are read-only."""
    mounts = {HERE / script: f"/adapter/{script}:ro", HERE / "templates": "/templates:ro", data / "codeclinic-code": "/code:ro",
              data / "mimic-iv-demo": "/demo:ro", data / "mimic-code": "/mimic-code:ro", **more}
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", *(x for k, v in mounts.items() for x in ("-v", f"{Path(k).resolve()}:{v}")),
                    "-w", "/tmp", IMAGE, "python", "-B", f"/adapter/{script}", *args], check=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    for arg in ("--data", "--out", "--cache"):
        ap.add_argument(arg, type=Path)
    ap.add_argument("--set")
    a = ap.parse_args()
    build_image()
    cache = a.cache / "demo-2.2"
    if not (cache / "data").is_dir():
        cache.mkdir(exist_ok=True)
        print("codeclinic: building the authors' database, once", flush=True)
        in_image("in_image.py", "database", data=a.data, more={cache: "/cache"})
    in_image("in_image.py", "tasks", a.set, data=a.data, more={cache: "/cache:ro", a.out: "/out"})
