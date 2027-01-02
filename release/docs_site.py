"""Build the docs site with every version in it: `python release/docs_site.py <folder> 0.4=HEAD 0.3=<commit>`.

The newest version comes first. Each one is built from its own commit into <folder>/<version>/, and the version menu of
the theme reads <folder>/versions.json. <folder>/index.html forwards to the newest released one. Nothing is published
from here. A version that isn't released yet is given as `0.4=HEAD:preview`: the menu and its pages say so, search
engines are asked to skip it, and nothing forwards to it.

It needs the docs tools: `uv run --locked --group docs python release/docs_site.py ...`.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

SITE = "https://medomni.ai/docs/"
STYLE, MENU = "docs/stylesheets/medomni.css", ".md-version { visibility: visible; }"
FORWARD = '<!doctype html><meta charset="utf-8"><title>MedOmni docs</title><meta http-equiv="refresh" content="0; url={0}/"><a href="{0}/">MedOmni docs</a>\n'


def build(version: str, commit: str, preview: bool, out: Path) -> None:
    """One version, from a copy of its commit: the working tree is never read."""
    with tempfile.TemporaryDirectory() as tmp:
        files = subprocess.run(["git", "archive", commit], check=True, capture_output=True).stdout
        tarfile.open(fileobj=BytesIO(files)).extractall(tmp, filter="data")
        config = Path(tmp) / "mkdocs.yml"
        text, n = re.subn(r"(?m)^site_url:.*$", f"site_url: {SITE}{version}/", config.read_text(encoding="utf-8"))
        if n != 1 or "provider: mike" not in text:
            sys.exit(f"{version} ({commit}): mkdocs.yml needs a site_url and the version menu (extra.version.provider: mike)")
        if preview:
            text = text.replace("\nextra:\n", "\nextra:\n  preview: true\n", 1)
        config.write_text(text, encoding="utf-8")
        style = Path(tmp) / STYLE
        if MENU not in style.read_text(encoding="utf-8"):  # 0.3's own style hides the menu
            with style.open("a", encoding="utf-8") as f:
                f.write(f"\n{MENU}\n")
        done = subprocess.run([sys.executable, "-m", "mkdocs", "build", "-q", "-d", str(out / version)], cwd=tmp, capture_output=True, text=True)
        if done.returncode:
            sys.exit(f"{version} ({commit}) was not built:\n{done.stderr[-2000:]}")


def main(args: list[str]) -> None:
    found = [re.fullmatch(r"(\d+\.\d+)=([^\s:]+)(:preview)?", a) for a in args[1:]]
    if not found or not all(found) or all(m[3] for m in found):
        sys.exit(__doc__)
    out, versions = Path(args[0]).resolve(), [(m[1], m[2], bool(m[3])) for m in found]
    newest = next(v for v, _, preview in versions if not preview)
    if out.exists() and any(out.iterdir()):
        sys.exit(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as at_once:
        list(at_once.map(lambda v: build(*v, out), versions))
    menu = [{"version": v, "title": f"{v} (preview)" if preview else v, "aliases": ["latest"] if v == newest else []} for v, _, preview in versions]
    (out / "versions.json").write_text(json.dumps(menu, indent=1) + "\n", encoding="utf-8")
    (out / "index.html").write_text(FORWARD.format(newest), encoding="utf-8")
    print(f"{out}: {', '.join(m['title'] for m in menu)}")


if __name__ == "__main__":
    main(sys.argv[1:])
