"""Make the tasks with the authors' own generator, from their list of studies. Runs inside Docker.

/repo is a writable copy of their repository, /images the images, /clinical.xlsx Duke's table. Writes /out/tasks.json.
"""
import json
import subprocess
import sys
from pathlib import Path

import yaml

REPO, IMAGES = Path("/repo"), Path("/images/studies")
sys.path[:0] = [str(REPO), str(REPO / "data/annotations")]
import duke_breast_clinical as duke  # noqa: E402
from src.tasks.tool_registry import TASK_TYPE_TOOLS  # noqa: E402

manifest = json.loads((REPO / "data/studies/study_manifest.json").read_text())["datasets"]
# The reports are not in their repository. Their own script makes them from the table and the list of series.
known = {s["patient_id"]: {"study_uid": s["study_uid"], "series": s["series"]} for s in manifest["duke_breast"]["studies"]}
reports = duke.build_reports(duke.parse_clinical_xlsx(Path("/clinical.xlsx")), known)
(REPO / "data/annotations/duke_breast_reports.json").write_text(json.dumps(reports))
for source in manifest.values():
    for study in source["studies"]:
        for s in study["series"]:
            have, to = IMAGES / study["study_uid"] / s["series_uid"], REPO / source["base_path"] / s["rel_path"]
            if have.is_dir():
                to.parent.mkdir(parents=True, exist_ok=True)
                to.symlink_to(have)
subprocess.run([sys.executable, "scripts/generate_tasks.py", "--from-manifest", "data/studies/study_manifest.json"], cwd=REPO, check=True,
               stdout=subprocess.DEVNULL)
tasks = [yaml.safe_load(p.read_text()) for p in sorted(REPO.glob("tasks/*/*.yaml"))]
Path("/out/tasks.json").write_text(json.dumps({"tasks": {t["id"]: t for t in tasks}, "tools": TASK_TYPE_TOOLS}))
