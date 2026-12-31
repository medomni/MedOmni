"""The import rule: which part may import which. The rules are in `medomni/pipeline/testing/import_rule.py`."""
import shutil
import time
from pathlib import Path

from medomni.pipeline.testing.import_rule import check_tree


def plant(root: Path, files: dict[str, str]) -> Path:
    pkg = root / "medomni"
    for rel, src in files.items():
        p = pkg / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(src)
    return pkg


def found(violations):
    return {(v.path, v.line) for v in violations}


def test_src_passes(repo):
    assert [str(v) for v in check_tree(repo / "src" / "medomni")] == []


def test_medomni_bench_builder_follows_construct_rule(repo, tmp_path):
    """Its files are in its own folder, and Python knows them as a part of construct."""
    shutil.copytree(repo / "benchmarks/medomni-bench/build", tmp_path / "medomni/pipeline/construct/build")
    checked = check_tree(tmp_path / "medomni")
    assert list((tmp_path / "medomni").rglob("*.py")) and [str(v) for v in checked] == []


def test_planted_violations_are_found(tmp_path):
    pkg = plant(tmp_path, {
        "__init__.py": "",
        "core/__init__.py": "",
        "core/a.py": "import os\nimport medomni.pipeline.x\n",
        "core/b.py": "from ..tools import y\n",
        "core/c.py": "from ... import z\n",
        "pipeline/__init__.py": "",
        "pipeline/a.py": "from medomni.pipeline import evaluate\n",
        "pipeline/tasks/a.py": "from ..construct.build import x\n",
        "pipeline/evaluate/a.py": "from medomni.pipeline import plugins, construct\nfrom medomni.tools.perception import g\n",
        "pipeline/construct/a.py": "import medomni.pipeline.evaluate\nimport medomni.tools.perception\n",
        "pipeline/construct/b.py": "import sys\nsys.path.insert(0, '/x')\n",
        "pipeline/construct/c.py": "import sys\nsys.path = []\n",
        "tools/perception/a.py": "from medomni.pipeline.evaluate import runs\n",
        "tools/perception/b.py": "from medomni import bench\n",
    })
    v = check_tree(pkg)
    assert found(v) == {
        ("medomni/core/a.py", 2),                 # core -> pipeline
        ("medomni/core/b.py", 1),                 # core -> tools, relative
        ("medomni/core/c.py", 1),                 # climbs out of the package
        ("medomni/pipeline/a.py", 1),             # shared code -> evaluate
        ("medomni/pipeline/tasks/a.py", 1),       # shared code -> construct, relative
        ("medomni/pipeline/evaluate/a.py", 1),    # evaluate -> construct
        ("medomni/pipeline/evaluate/a.py", 2),    # evaluate -> tools
        ("medomni/pipeline/construct/a.py", 2),   # construct -> tools
        ("medomni/pipeline/construct/b.py", 2),   # sys.path edit
        ("medomni/pipeline/construct/c.py", 2),   # sys.path assignment
        ("medomni/tools/perception/a.py", 1),     # tools -> evaluate
        ("medomni/tools/perception/b.py", 1),     # an old name
    }, [str(x) for x in v]


def test_allowed_imports_pass(tmp_path):
    pkg = plant(tmp_path, {
        "__init__.py": "",
        "core/__init__.py": "from . import protocol\nfrom .protocol import x\nimport medomni\nfrom medomni import __version__\n",
        "pipeline/__init__.py": "from medomni import core\nfrom medomni.pipeline import families\n",
        "pipeline/evaluate/__init__.py": "import medomni.pipeline\nfrom medomni.pipeline.plugins import Piece\nfrom .runs import b\n",
        "pipeline/construct/__init__.py": "from medomni.pipeline.evaluate import x\nfrom medomni.pipeline import y\nfrom ..evaluate import z\n",
        "pipeline/review/__init__.py": "from medomni.pipeline.evaluate import harbor\n",
        "tools/perception/__init__.py": "from medomni.pipeline import families\nimport numpy\n",
    })
    assert [str(x) for x in check_tree(pkg)] == []


def test_file_outside_projects(tmp_path):
    pkg = plant(tmp_path, {"__init__.py": "", "extra/a.py": ""})
    assert [v.path for v in check_tree(pkg)] == ["medomni/extra/a.py"]


def test_fast(repo):
    t = time.perf_counter()
    check_tree(repo / "src" / "medomni")
    assert time.perf_counter() - t < 2.0
