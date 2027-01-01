"""MkDocs hook: give the pages the version in pyproject.toml, so the banner always names the current release."""

import tomllib
from pathlib import Path


def on_config(config):
    project = Path(config.config_file_path).parent / "pyproject.toml"
    config.extra["release"] = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    return config
