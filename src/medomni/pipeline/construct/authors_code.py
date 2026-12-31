"""Run the authors' own code, for a recipe or a score that needs it.

Why a container: the code is someone else's, it often needs old or large packages, and it reads licensed data. So it
gets its own packages, no network, and can change nothing but one folder.
"""
import hashlib
import subprocess
import tempfile
from pathlib import Path


def run(command: list[str], *, dockerfile: Path, read: dict[Path, str], write: Path, env: dict[str, str] = {}) -> None:
    """Run `command` in the image of `dockerfile`.

    `read` says which files and folders it can read, and where it finds them. `write` is the one folder it can change,
    which it finds at /out. Usually `dockerfile` is the one of the task's tests, so that both use the same packages. Its
    COPY lines are left out: they would put the tests into the image, and here everything comes in through `read`.
    """
    text = "\n".join(x for x in dockerfile.read_text().splitlines() if not x.startswith("COPY")) + "\n"
    image = f"medomni/authors-code:{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    with tempfile.TemporaryDirectory() as empty:
        subprocess.run(["docker", "build", "-q", "-t", image, "-f", "-", empty], input=text, text=True, check=True, stdout=subprocess.DEVNULL)
    mounts = [f"{Path(here).resolve()}:{there}:ro" for here, there in read.items()] + [f"{Path(write).resolve()}:/out"]
    subprocess.run(["docker", "run", "--rm", "--network", "none", "--cap-drop", "ALL", "-w", "/tmp", *(x for m in mounts for x in ("-v", m)),
                    *(x for k, v in env.items() for x in ("-e", f"{k}={v}")), image, *command], check=True)
