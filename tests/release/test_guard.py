"""The push guard and the local CI script, against a local stand-in remote only: no network, no real push."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.release.test_datacheck import ID, commit, git

REPO = Path(__file__).resolve().parents[2]
RELEASE = ("datacheck.py", "datacheck-allow.yaml", "guard.py", "hooks/pre-push")


def push(repo, remote, *refspecs):
    env = {**os.environ, "MEDOMNI_GUARD_PYTHON": sys.executable}
    return subprocess.run(["git", "push", "--quiet", remote, *refspecs], cwd=repo, capture_output=True, text=True, env=env)


@pytest.fixture
def guarded(tmp_path):
    """A toy repository with the real guard and a stand-in remote, `origin`."""
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.name", "Dev")
    git(repo, "config", "user.email", "dev@example.org")
    files = {f"release/{f}": (REPO / "release" / f).read_text() for f in RELEASE}
    commit(repo, "start", {**files, "README.md": "hi\n", "src/a.py": "a = 1\n"})
    os.chmod(repo / "release/hooks/pre-push", 0o755)
    git(repo, "config", "core.hooksPath", "release/hooks")
    git(tmp_path, "init", "-q", "--bare", "origin.git")
    git(repo, "remote", "add", "origin", str(tmp_path / "origin.git"))
    return repo


def test_a_clean_branch_is_pushed(guarded):
    r = push(guarded, "origin", "main", "main:refs/heads/dev/x")
    assert r.returncode == 0, r.stderr
    assert git(guarded.parent / "origin.git", "rev-parse", "dev/x") == git(guarded, "rev-parse", "main")


def test_a_patient_id_is_refused(guarded):
    commit(guarded, "ids", {"src/ids.txt": f"subject {ID}\n"})
    r = push(guarded, "origin", "main")
    assert r.returncode != 0 and "mimic-id in src/ids.txt" in r.stderr


def test_a_stray_data_file_is_refused(guarded):
    commit(guarded, "data", {"src/labels.csv": "a,b\n"})
    r = push(guarded, "origin", "main")
    assert r.returncode != 0 and "data-file in src/labels.csv" in r.stderr


def test_the_private_folder_is_refused(guarded):
    commit(guarded, "notes", {"private/docs/plan.md": "a private plan\n"})
    r = push(guarded, "origin", "main")
    assert r.returncode != 0 and "holds private/" in r.stderr


def test_a_branch_can_be_deleted(guarded):
    assert push(guarded, "origin", "main:refs/heads/dev/x").returncode == 0
    assert push(guarded, "origin", ":refs/heads/dev/x").returncode == 0


@pytest.fixture(scope="module")
def checkout(tmp_path_factory):
    """A clean clone of this repository's HEAD, with the release folder as it is in the worktree."""
    d = tmp_path_factory.mktemp("ci") / "clone"
    subprocess.run(["git", "clone", "--quiet", "--shared", str(REPO), str(d)], check=True)
    subprocess.run(["git", "checkout", "--quiet", git(REPO, "rev-parse", "HEAD")], cwd=d, check=True)
    for f in ("ci.sh", "datacheck.py", "datacheck-allow.yaml"):  # until they are committed
        shutil.copy(REPO / "release" / f, d / "release" / f)
    subprocess.run(["git", "add", "release"], cwd=d, check=True)
    if subprocess.run(["git", "status", "--porcelain"], cwd=d, capture_output=True, text=True).stdout.strip():
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "release/ as in the worktree"],
                       cwd=d, check=True)
    return d


def ci(d):
    return subprocess.run(["sh", "release/ci.sh"], cwd=d, capture_output=True, text=True,
                          env={**os.environ, "MEDOMNI_PYTHON": sys.executable})


def test_the_ci_script_passes_on_a_clean_checkout(checkout):
    r = ci(checkout)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
    assert "0 unresolved" in r.stdout and "release-check: ok" in r.stdout


def test_the_ci_script_fails_on_a_planted_record_id(checkout, tmp_path):
    d = tmp_path / "planted"
    subprocess.run(["git", "clone", "--quiet", "--shared", str(checkout), str(d)], check=True)
    (d / "src/medomni/planted.txt").write_text(f"files/p12/p{ID}/s1/record.hea\n")
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "add", "-A"], cwd=d, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "plant"], cwd=d, check=True)
    r = ci(d)
    assert r.returncode != 0 and "1 unresolved" in r.stdout
