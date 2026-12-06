"""release/datacheck.py on toy repositories: it finds a patient id in the tree and in an old version."""
import importlib.util
import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "release" / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


dc = _load("datacheck")
ID = "1" + "2" * 7  # shaped like a MIMIC subject id


def git(repo, *a, env=None):
    return subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True,
                          env={**os.environ, **(env or {})}).stdout.strip()


def commit(repo, msg, files=(), remove=(), author=("Ada", "ada@example.org")):
    for rel, text in dict(files).items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    for rel in remove:
        git(repo, "rm", "-q", rel)
    git(repo, "add", "-A")
    env = {"GIT_AUTHOR_NAME": author[0], "GIT_AUTHOR_EMAIL": author[1], "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z",
           "GIT_COMMITTER_NAME": "Committer", "GIT_COMMITTER_EMAIL": "c@example.org", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
    git(repo, "commit", "-q", "-m", msg, env=env)
    return git(repo, "rev-parse", "HEAD")


def toy(tmp_path):
    repo = tmp_path / "toy"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    commit(repo, "start", {"README.md": "hi\n", "src/b.py": f"b = {ID}\n"})
    commit(repo, "clean", {"src/b.py": "b = 0\n"})
    return repo


def test_an_id_in_an_old_version_is_found_only_in_the_history(tmp_path):
    repo = toy(tmp_path)
    assert ("src/b.py", "mimic-id", None) in dc.check(repo, "HEAD", history=True, allow=[])["hits"]
    assert not [h for h in dc.check(repo, "HEAD", history=False, allow=[])["hits"] if h[1] == "mimic-id"]


def test_a_data_file_outside_its_homes_is_found(tmp_path):
    repo = toy(tmp_path)
    commit(repo, "data", {"src/x.csv": "a,b\n", "src/testdata/y.csv": "a,b\n"})
    hits = dc.check(repo, "HEAD", allow=[])["hits"]
    assert ("src/x.csv", "data-file", None) in hits and not [h for h in hits if h[0] == "src/testdata/y.csv"]


def test_the_repository_passes_the_data_check():
    r = dc.check(REPO, "HEAD")
    assert [h for h in r["hits"] if h[2] is None] == []
