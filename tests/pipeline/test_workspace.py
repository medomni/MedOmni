"""The workspace config (part 7): found under MEDOMNI_HOME or ~/.medomni; absolute paths; errors name the field."""
import pytest
import yaml

from medomni.pipeline import workspace
from medomni.pipeline.contracts import ContractError

from .contract_examples import EXAMPLES

FULL = dict(EXAMPLES["workspace-config"][0], hf_cache="/srv/ws/hf", scratch="/srv/ws/tmp")


def _write(d, data):
    d.mkdir(parents=True, exist_ok=True)
    (d / "workspace.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")


def test_full_config_loads(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDOMNI_HOME", str(tmp_path / "ws"))
    _write(tmp_path / "ws", FULL)
    cfg = workspace.load()
    assert cfg.cache == "/srv/ws/cache" and cfg.hf_cache == "/srv/ws/hf"
    assert str(workspace.dataset_path(cfg, "dummy")) == "/srv/data/dummy"
    with pytest.raises(workspace.WorkspaceError, match="datasets.mimic-iv.path"):
        workspace.dataset_path(cfg, "mimic-iv")


@pytest.mark.parametrize("change, field", [
    ({"cache": None}, "cache"),
    ({"tasks": "relative/tasks"}, "tasks"),
    ({"datasets": {"dummy": {"path": "data/dummy"}}}, "datasets.dummy.path"),
    ({"colour": "blue"}, "colour"),
])
def test_refused_configs_name_the_field(tmp_path, monkeypatch, change, field):
    data = dict(FULL)
    for k, v in change.items():
        data.pop(k) if v is None else data.__setitem__(k, v)
    monkeypatch.setenv("MEDOMNI_HOME", str(tmp_path / "ws"))
    _write(tmp_path / "ws", data)
    with pytest.raises(ContractError) as e:
        workspace.load()
    assert field in str(e.value)


def test_medomni_home_wins(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    _write(tmp_path / "home/.medomni", dict(FULL, cache="/from/home"))
    _write(tmp_path / "ws", dict(FULL, cache="/from/env"))
    monkeypatch.setenv("MEDOMNI_HOME", str(tmp_path / "ws"))
    assert workspace.load().cache == "/from/env"
    monkeypatch.delenv("MEDOMNI_HOME")
    assert workspace.load().cache == "/from/home"


def test_no_config_is_a_clear_error(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.delenv("MEDOMNI_HOME")
    with pytest.raises(workspace.WorkspaceError, match="no workspace config .*set MEDOMNI_HOME"):
        workspace.load()
    monkeypatch.setenv("MEDOMNI_HOME", str(tmp_path / "ws"))
    with pytest.raises(workspace.WorkspaceError, match="no workspace config"):
        workspace.load()


def test_relative_medomni_home_is_refused(monkeypatch):
    monkeypatch.setenv("MEDOMNI_HOME", "ws")
    with pytest.raises(workspace.WorkspaceError, match="absolute"):
        workspace.home()


def test_ensure_writes_a_default_config_once(tmp_path, monkeypatch, capsys):
    home = tmp_path / "ws"
    monkeypatch.setenv(workspace.ENV, str(home))
    cfg = workspace.ensure()
    assert str(cfg.tasks) == str(home / "tasks") and cfg.datasets == {}
    assert "wrote" in capsys.readouterr().err and (home.stat().st_mode & 0o077) == 0
    workspace.ensure()
    assert capsys.readouterr().err == ""


def _open(*paths, mode=0o755):
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)
        p.chmod(mode)


@pytest.fixture
def shared(monkeypatch):
    """A folder every user can reach. pytest's own temp folder is private, so one is made beside it."""
    import shutil
    import tempfile
    from pathlib import Path

    d = Path(tempfile.mkdtemp(dir="/tmp")).resolve()
    d.chmod(0o755)
    monkeypatch.setattr(workspace, "_warned", set())
    yield d
    shutil.rmtree(d)


def test_a_workspace_others_can_read_is_named_once(shared, monkeypatch, capsys):
    ws, tasks = shared / "ws", shared / "big disk" / "tasks"
    _open(ws, tasks.parent, tasks)
    _write(ws, dict(FULL, cache=str(ws / "cache"), tasks=str(tasks), runs=str(ws / "runs"), results=str(ws / "r.jsonl")))
    _open(ws / "cache")  # inside the workspace: closing the workspace closes it
    monkeypatch.setenv(workspace.ENV, str(ws))
    workspace.load()
    assert capsys.readouterr().err.endswith(f"chmod go-rwx {ws} '{tasks}'\n")
    workspace.load()
    assert capsys.readouterr().err == ""


def test_a_private_workspace_says_nothing(shared, monkeypatch, capsys):
    ws = shared / "home" / "ws"
    _open(ws)
    _open(ws.parent, mode=0o700)  # open itself, but nobody else can reach it
    _write(ws, dict(FULL, cache=str(ws / "cache"), tasks=str(ws / "tasks"), runs=str(ws / "runs"), results=str(ws / "r.jsonl")))
    monkeypatch.setenv(workspace.ENV, str(ws))
    workspace.load()
    assert capsys.readouterr().err == "" and not workspace.exposed(shared / "missing")


def test_a_shared_group_counts_as_other_users(shared, monkeypatch):
    ws = shared / "ws"
    _open(ws, mode=0o750)
    monkeypatch.setattr(workspace, "_private_group", lambda gid: False)
    assert workspace.exposed(ws)
    monkeypatch.setattr(workspace, "_private_group", lambda gid: True)
    assert not workspace.exposed(ws)
