"""Single mistakes in a good recipe, so that only that mistake can be the reason to stop it.

Each one changes a copy of the good recipe, or of the data where the mistake is there.
"""
import csv
import gzip
import itertools
from pathlib import Path


def _rows(data: Path, table: str, n: int) -> list[dict]:
    with gzip.open(data / f"core/hosp/{table}.csv.gz", "rt", newline="") as f:
        return list(itertools.islice(csv.DictReader(f), n))


def _swap(file: Path, old: str, new: str) -> None:
    text = file.read_text()
    if text.count(old) != 1:
        raise ValueError(f"{file.name}: the place for the mistake is there {text.count(old)} times")
    file.write_text(text.replace(old, new))


def patient_id(recipe, data):
    with open(recipe / "builder.py", "a") as f:
        f.write(f"# odd values for {_rows(data, 'patients', 1)[0]['subject_id']}, check again\n")


def open_network(recipe, data):
    _swap(recipe / "templates/lookup/task.toml", '[environment]\nbuild_timeout_sec = 300.0\nnetwork_mode = "no-network"', "[environment]\nbuild_timeout_sec = 300.0")


def no_seed(recipe, data):
    _swap(recipe / "builder.py", 'sorted(found, key=lambda p: hashlib.sha256(f"7|{p}".encode()).hexdigest())', '__import__("random").sample(sorted(found), len(found))')


def wrong_version(recipe, data):
    (data / "core/CHANGELOG.txt").write_text("MIMIC-IV v2.2\n")


def lost_case(recipe, data):
    _swap(recipe / "builder.py", "            until, value, labs = found[person]\n", "            until, value, labs = found[person]\n            if n == 13:\n                continue  # a file could not be read\n")
