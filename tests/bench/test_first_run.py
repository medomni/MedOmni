"""The first run (R-220): no licence, no key, no setup. In its own module: `test_runs` replaces the set loader."""
from medomni.bench import runs as runs_mod
from medomni.core import workspace
from medomni.core.contracts import RunRecord, load_lines


def test_the_first_run_needs_no_setup(tmp_path, monkeypatch, capsys):
    """One command on an empty workspace: default config, dummy data, build, the stand-in agent, then a score (R-220)."""
    monkeypatch.setenv(workspace.ENV, str(tmp_path / "ws"))
    (job,) = runs_mod.run("medomni-bench/first-run", "stand-in")
    task_set = runs_mod.load_set("medomni-bench/first-run")[0]
    assert len(load_lines(job / "runs.jsonl", RunRecord)) == 20 * len(task_set.tasks)
    assert runs_mod.score("medomni-bench/first-run") == 0
    out = capsys.readouterr().out
    assert "generated data" in out and all(e.task in out for e in task_set.tasks)
    ws = workspace.load()
    assert all(str(tmp_path / "ws" / "dummy") in str(d.path) for d in ws.datasets.values())


def test_an_agent_is_a_name_or_a_file_you_wrote(tmp_path, monkeypatch, capsys):
    from medomni.bench import agent

    monkeypatch.chdir(tmp_path)  # outside a clone, a new agent config goes in the current folder
    assert agent.new_agent("my-agent") == 0 and (tmp_path / "my-agent.yaml").is_file()
    assert "--agent my-agent.yaml" in capsys.readouterr().out
    assert runs_mod.load_agent("my-agent.yaml").name == "my-agent"
    assert runs_mod.load_agent("stand-in").runner == "replay"
    for bad, says in (("nothing.yaml", "no agent config file"), ("nobody", "or name a file")):
        try:
            runs_mod.load_agent(bad)
            raise AssertionError(bad)
        except runs_mod.RunError as e:
            assert says in str(e)
