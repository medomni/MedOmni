"""Encoder image builds. An image gets the shared runtime, the Pipeline's shared code and its own folder, at their
repository paths. The build context is staged per encoder in `build/docker-context/<id>/` (gitignored): hard links
to the paths its `Dockerfile.dockerignore` allows, weights included. Staging works with Docker's legacy builder,
which reads no per-Dockerfile ignore file and would otherwise upload the whole repository; hard links cost no disk.

The build key is the sha256 over the files an image is built from (git's view: tracked plus untracked, minus
.gitignore, so downloaded weights are left out while their pins are in). Same commit, same key on any machine; a
runtime change stales every encoder.
"""
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path

from medomni.pipeline import places

from . import ENCODERS, LABEL_NS, RegistryError, encoder_id, repo_root, tag

# What every image copies besides its own folder (the Dockerfiles copy exactly these)
SHARED = ("src/medomni/__init__.py", "src/medomni/pipeline", "src/medomni/tools/__init__.py",
          "src/medomni/tools/perception/__init__.py", "src/medomni/tools/perception/runtime", "datasets/families")
# ... less what builds, runs and checks tasks. An encoder never uses it, and a change to it leaves every image as it is
LEFT_OUT = tuple("src/medomni/pipeline/" + part
                 for part in ("benchmarks.py", "checks", "construct", "data", "evaluate", "review"))
_SKIP_PARTS = {"__pycache__", ".pytest_cache"}
# Where the shared code was in 0.3, and where it is now: the Dockerfile of a plug-in written for 0.3 names only the first
OLD, NEW = "src/medomni/core", "src/medomni/pipeline"
OLD_RUNTIME, NEW_RUNTIME = "medomni/perception", "medomni/tools/perception"


def left_out(path, repo) -> bool:
    path = Path(path).resolve()
    return any(path.is_relative_to(Path(repo).resolve() / rel) for rel in LEFT_OUT)


def placed(path, edir, repo) -> str:
    """A file's path in the build context. An encoder's own files sit at `tools/perception/encoders/<family>/<encoder>/`,
    wherever its folder is: a plug-in's encoder uses the same Dockerfile as one in the repository. An encoder written
    for 0.3 copies from 0.3's folders, so its context has those."""
    path, edir = Path(path).resolve(), Path(edir).resolve()
    if path.is_relative_to(edir):
        home = Path(_name(ENCODERS, edir)) / edir.parent.name / edir.name
        return (home / path.relative_to(edir)).as_posix()
    return _name(path.relative_to(Path(repo).resolve()).as_posix(), edir)


def _name(path: str, edir) -> str:
    """A repository path under the name this encoder's Dockerfile.dockerignore uses for its folder."""
    ignore = Path(edir) / "Dockerfile.dockerignore"
    lines = [x[1:].strip() for x in ignore.read_text(encoding="utf-8").splitlines() if x.startswith("!")] if ignore.is_file() else []
    for new, old in places.MOVED:
        if (path == new or path.startswith(new + "/")) and any(x == old or x.startswith(old + "/") for x in lines):
            return old + path[len(new):]
    return path


def context_files(edir, repo=None):
    repo = Path(repo or repo_root(edir))
    files = []
    for base in (*(places.at(repo, rel) for rel in SHARED), Path(edir).resolve()):
        if base.is_file():
            files.append(base)
            continue
        listed = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=base,
                                capture_output=True, text=True)
        paths = ([base / line for line in listed.stdout.splitlines()] if listed.returncode == 0
                 else list(base.rglob("*")))
        files += sorted(p for p in paths
                        if p.is_file() and not _SKIP_PARTS & set(p.parts) and p.suffix != ".pyc" and not left_out(p, repo))
    return files


def build_key(edir, repo=None):
    repo = Path(repo or repo_root(edir))
    digest = hashlib.sha256()
    for path in context_files(edir, repo):
        digest.update(placed(path, edir, repo).encode() + b"\0")
        digest.update(path.read_bytes() + b"\0")
    return "sha256:" + digest.hexdigest()


def git_rev(paths, repo):
    """The HEAD commit, or 'dev-dirty' when any of the paths has uncommitted changes."""
    rel = [str(p.relative_to(repo)) for p in (Path(p).resolve() for p in paths) if p.is_relative_to(repo)]
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *rel], cwd=repo,
                           capture_output=True, text=True).stdout.strip()
    return "dev-dirty" if dirty else head


def allowed(edir) -> list[str]:
    """The repository paths an encoder's image is built from: the `!` lines of its `Dockerfile.dockerignore`."""
    ignore = Path(edir) / "Dockerfile.dockerignore"
    if not ignore.is_file():
        raise RegistryError(f"{encoder_id(edir)}: no Dockerfile.dockerignore")
    paths = [line[1:].strip().rstrip("/") for line in ignore.read_text(encoding="utf-8").splitlines() if line.startswith("!")]
    if not written_for_03(paths):
        return paths
    return [p.replace(OLD_RUNTIME, NEW_RUNTIME) for p in paths] + [NEW, "src/medomni/tools/__init__.py"]


def written_for_03(paths) -> bool:
    return OLD in paths and NEW not in paths


def with_new_code(dockerfile: str) -> str:
    """A 0.3 Dockerfile that copies the code from where it is now: the shared code beside the Core, the runtime in place
    of the old one. Its command may keep the old name of the runtime."""
    lines = []
    for line in dockerfile.splitlines(keepends=True):
        copies = line.split()[:1] == ["COPY"]
        lines.append(line.replace(OLD_RUNTIME, NEW_RUNTIME) if copies else line)
        if copies and OLD in [w.rstrip("/") for w in line.split()]:
            lines += [line.rstrip("\n").replace("medomni/core", "medomni/pipeline") + "\n",
                      "COPY src/medomni/tools/__init__.py medomni/tools/\n"]
    return "".join(lines)


def stage(edir, repo=None) -> Path:
    """Hard-link the allowed paths and the Dockerfile into `build/docker-context/<id>/`; returns that folder."""
    edir = Path(edir).resolve()
    repo = Path(repo or repo_root(edir)).resolve()
    dst = repo / "build/docker-context" / encoder_id(edir)
    if dst.exists():
        shutil.rmtree(dst)
    home = placed(edir, edir, repo)
    for rel in (*allowed(edir), f"{home}/Dockerfile"):
        src = edir / Path(rel).relative_to(home) if Path(rel).is_relative_to(home) else places.at(repo, rel)
        if not src.exists():
            raise RegistryError(f"{encoder_id(edir)}: {rel} is allowed in the build but missing")
        files = [src] if src.is_file() else sorted(p for p in src.rglob("*") if p.is_file()
                                                    and not _SKIP_PARTS & set(p.parts) and p.suffix != ".pyc"
                                                    and not left_out(p, repo))
        for f in files:
            target = dst / placed(f, edir, repo)
            if target.exists():  # allowed twice, e.g. a folder and a file inside it
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(f, target)
            except OSError:  # another file system: copy
                shutil.copy2(f, target)
    if {OLD, NEW} <= set(allowed(edir)):
        file = dst / home / "Dockerfile"
        text = file.read_text(encoding="utf-8")
        if NEW not in text:
            file.unlink()  # a hard link to the plug-in's own file, which stays as it is
            file.write_text(with_new_code(text), encoding="utf-8")
    return dst


LICENSE_LABEL = f"{LABEL_NS}.license"  # the card's licence, on the image (R-158 D1; `studio release-check` reads it)


def command(edir, repo=None, image_tag="dev", context=None):
    """The docker build command for one encoder folder, over its staged context (`stage`)."""
    import yaml

    edir, repo = Path(edir).resolve(), Path(repo or repo_root(edir)).resolve()
    eid = encoder_id(edir)
    context = Path(context) if context else repo
    card = yaml.safe_load((edir / "card.yaml").read_text(encoding="utf-8")) if (edir / "card.yaml").is_file() else {}
    return ["docker", "build", "-t", tag(eid, image_tag),
            "--label", f"{LABEL_NS}.encoder_id={eid}",
            *(["--label", f"{LICENSE_LABEL}={card['license']}"] if (card or {}).get("license") else []),
            "--label", f"{LABEL_NS}.build_key={build_key(edir, repo)}",
            "--label", f"{LABEL_NS}.source_rev={git_rev([repo / p for p in SHARED] + [edir], repo)}",
            "-f", str(context / placed(edir, edir, repo) / "Dockerfile"), str(context)]


def image_labels(image):
    out = subprocess.run(["docker", "image", "inspect", "--format", "{{json .Config.Labels}}|{{.Id}}", image],
                         capture_output=True, text=True)
    if out.returncode:
        return None, None
    labels, image_id = out.stdout.strip().rsplit("|", 1)
    return json.loads(labels) or {}, image_id


def build(edir, repo=None, image_tag="dev", log=None):
    """Build one image; returns (tag, image id). Raises RegistryError when docker is missing or the build fails."""
    if not shutil.which("docker"):
        raise RegistryError("docker not found on this machine")
    edir = Path(edir).resolve()
    if not (edir / "Dockerfile").is_file():
        raise RegistryError(f"{encoder_id(edir)}: no Dockerfile")
    context = stage(edir, repo)
    try:
        cmd = command(edir, repo, image_tag, context)
        rc = subprocess.call(cmd, stdout=log, stderr=subprocess.STDOUT if log else None)
    finally:
        shutil.rmtree(context, ignore_errors=True)
    if rc:
        raise RegistryError(f"{encoder_id(edir)}: docker build failed (exit {rc})")
    image = tag(encoder_id(edir), image_tag)
    labels, image_id = image_labels(image)
    key = next(c.split("=", 1)[1] for c in cmd if c.startswith(f"{LABEL_NS}.build_key="))
    if not image_id or (labels or {}).get(f"{LABEL_NS}.build_key") != key:
        raise RegistryError(f"{encoder_id(edir)}: the built image does not carry the expected build_key label")
    return image, image_id
