"""Studio's test data (R-147): the dummy dataset packages in the v1 builder's format, and its check for the testing kit."""
from pathlib import Path as _Path

DATASETS = _Path(__file__).resolve().parent / "datasets"


def plugin_datasets() -> None:
    """Every dataset package a plug-in adds: its files, the checks across them, and dummy data written and loaded."""
    from medomni.pipeline.testing import CheckFailed, plugin_content
    from medomni.pipeline.construct.data import package_problems

    problems = [f"{d.full_name}: {p}" for d in plugin_content("datasets") for p in package_problems(d.path)]
    if problems:
        raise CheckFailed(problems)
