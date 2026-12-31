"""Start the authors' services with the images of one task, and put their viewer at the start of it, as their runner does."""
import json
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from src.controller.agent_client import AgentClient
from src.tasks.base_task import Task

ARCHIVE, IMAGES = "http://127.0.0.1:8042", "http://127.0.0.1:5000"


def wait(what, ready, seconds=180):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if ready():
                return
        except OSError:
            pass
        time.sleep(0.5)
    sys.exit(f"{what} did not start")


def answers(url):
    return lambda: urllib.request.urlopen(url, timeout=5).read() is not None


def services(given):
    """The image server with this task's studies, the image service, and the viewer in its browser."""
    with open("/etc/hosts", "a") as f:
        f.write("127.0.0.1 orthanc\n")
    quiet = {"stdout": subprocess.DEVNULL}
    subprocess.Popen(["Orthanc", "/etc/orthanc/"], **quiet, stderr=subprocess.DEVNULL)
    subprocess.Popen(["/venv/bin/uvicorn", "main:app", "--host", "127.0.0.1", "--port", "5000", "--log-level", "warning"], cwd="/preprocessor", **quiet)
    wait("the image server", answers(ARCHIVE + "/system"))
    files = []
    for s in given["series"]:
        found = sorted(Path("/studies", s["study"], s["series"]).glob("*.dcm"))
        if len(found) != s["files"]:
            sys.exit(f"series {s['series']} has {len(found)} files, not {s['files']}")
        files += found

    def push(path):
        ask = urllib.request.Request(ARCHIVE + "/instances", path.read_bytes(), {"Content-Type": "application/dicom"})
        return json.loads(urllib.request.urlopen(ask, timeout=60).read())["Status"]

    with ThreadPoolExecutor(8) as pool:
        bad = [s for s in pool.map(push, files) if s != "Success"]
    if bad:
        sys.exit(f"the image server refused {len(bad)} files: {bad[0]}")
    wait("the image service", answers(IMAGES + "/healthz"))
    subprocess.Popen(["sh", "/app/entrypoint.sh"], cwd="/app", **quiet)
    client = AgentClient("http://127.0.0.1:4000")
    wait("the viewer", client.is_ready)
    return client


def reset(client, task):
    """As BenchmarkRunner._run_task of the authors."""
    both = task.baseline_study_uid and task.followup_study_uid
    client.task_reset(study_uid=task.study_uid, series_uid=task.initial_series_uid, slice_index=task.initial_slice_index,
                      additional_study_uids=[task.baseline_study_uid] if both else [])


def load(path="/task.json"):
    given = json.loads(Path(path).read_text())
    return given, Task(given["task"])
