"""Start the authors' own code in Docker, with no network. Both cases.py and parity.py use it."""
import json
import subprocess
import tarfile
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
IMAGE = "medomni/abra-generate:1"


def unpack(data, to):
    """Their repository, at the commit the adapter follows."""
    with tarfile.open(data / "abra/repo.tar.gz") as repo:
        repo.extractall(to, filter="data")
    return next(p for p in Path(to).iterdir() if p.is_dir())


def python(args, mounts, **more):
    subprocess.run(["docker", "build", "-q", "-t", IMAGE, str(HERE / "generate")], check=True, stdout=subprocess.DEVNULL)
    binds = [x for host, box in mounts.items() for x in ("-v", f"{Path(host).resolve()}:{box}")]
    return subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", *binds, IMAGE, "python", "-B", *args], check=True, **more)


def tasks(data):
    """Every task their generator writes: its id -> the task. And the tools of each task type."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "out").mkdir()
        python(["/generate/generate.py"], {unpack(data, Path(tmp) / "repo"): "/repo", HERE / "generate": "/generate:ro",
               data / "abra/clinical.xlsx": "/clinical.xlsx:ro", data / "abra-images": "/images:ro", Path(tmp) / "out": "/out"})
        made = json.loads((Path(tmp) / "out/tasks.json").read_text())
    return made["tasks"], made["tools"]
