"""What this package's CI runs: MedOmni's own checks on everything it adds, then its task from build to score."""
from medomni.pipeline.evaluate import runs
from medomni.pipeline import workspace
from medomni.pipeline.testing import run_checks


def test_medomni_checks_pass():
    failed = [f"{r.name}: {r.message}" for r in run_checks() if not r.ok]
    assert not failed, "\n".join(failed)


def test_the_task_runs_and_scores(tmp_path, monkeypatch, capsys):
    """On generated data, with MedOmni's stand-in agent: no licence, no key, no Docker."""
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "workspace"))
    runs.run("example/first-run", "stand-in")
    assert runs.score("example/first-run") == 0
    assert "example_aki@n20" in capsys.readouterr().out
