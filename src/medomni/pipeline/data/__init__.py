"""Data: read a dataset the way its folder says, and look values up in your copy.

A dataset is described once, in its package. After that, every benchmark gets the same table of events, whatever the
hospital calls its files and columns. The table is made once and kept, so the second benchmark doesn't read the raw
files again.
"""
from __future__ import annotations

import bz2
import gzip
import json
import lzma
import os
import re
import shutil
import urllib.request
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlsplit

from medomni.pipeline import places
from medomni.pipeline.hashing import sha256_file



def package(dataset: str) -> Path | None:
    """The dataset's package: how to read it, and its policy.yaml."""
    return places.find("datasets", dataset)


def events_file(builder, dataset: str) -> Path:
    from medomni.pipeline.loading import build

    found = package(dataset)
    if found is None:
        raise LookupError(f"no dataset package named {dataset}")
    return build(found, builder.data / dataset, kept(builder))[0].path / "events.parquet"


def kept(builder):
    """The builder's cache: what was made once from the raw files, and is read again after that."""
    from medomni.pipeline.cache import open_cache

    return open_cache({"backend": "folder", "path": str(builder.cache)})


def events(builder, dataset: str):
    """Everything that happened to every patient: subject_id, time, code, numeric_value, text_value, visit_id."""
    import pandas

    return pandas.read_parquet(events_file(builder, dataset))


def copy_version(dataset: str, copy: Path) -> str | None:
    """The version of your copy, by the rule in the dataset's package.

    Some releases carry no file that states their version (BDSP, VitalDB). Their package then has no rule, and your copy
    counts as the version that the package describes: you say which release you downloaded, as you do by asking for it.
    None when there is no package, or it describes no version: then nobody can tell.
    """
    import yaml

    from medomni.pipeline.loading import copy_version as read

    found = package(dataset)
    if found and not (found / "dataset.yaml").is_file():
        raise ValueError(f"datasets/{found.name} has no dataset.yaml, which says how to read the data and its version")
    if not found:
        return None
    described = yaml.safe_load((found / "dataset.yaml").read_text(encoding="utf-8")) or {}
    rule = (described.get("verify") or {}).get("version")
    if rule:
        return read(copy, rule) or ""
    stated = (described.get("description") or {}).get("version")
    return str(stated) if stated else None


RECEIPT = ".medomni-fetched.json"  # written by `fetch` into a copy that MedOmni fetched itself


def fetch(dataset, copy: Path, get=None) -> None:
    """Fetch the public files that the card lists for this dataset into `copy`, and check the hash of each.

    Only a copy made here counts as public data (privacy.licensed): MedOmni saw each file come from a public address.
    A copy that somebody put there by hand does not, whatever its hashes are, because a card can list the hashes of
    licensed files. `get(url, to)` downloads one file; the default is a plain HTTPS request.
    """
    if not dataset.downloads:
        raise ValueError(f"{dataset.name} lists no public files under `downloads`")
    wrong = [d.url for d in dataset.downloads if urlsplit(d.url).scheme != "https" or not urlsplit(d.url).hostname]
    if wrong:
        raise ValueError(f"{dataset.name}: {len(wrong)} addresses under `downloads` are no public https address")
    (copy / RECEIPT).unlink(missing_ok=True)
    for d in dataset.downloads:
        to, part = copy / d.to, copy / (d.to + ".part")
        to.parent.mkdir(parents=True, exist_ok=True)
        (get or _download)(d.url, part)
        if sha256_file(part) != d.sha256:
            part.unlink()
            raise ValueError(f"{dataset.name}: {d.to} has another hash than benchmark.toml names, so it is not the published file")
        part.replace(to)
    (copy / RECEIPT).write_text(json.dumps({"files": {d.to: {"url": d.url, "sha256": d.sha256} for d in dataset.downloads}}, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _download(url: str, to: Path) -> None:
    with urllib.request.urlopen(url, timeout=120) as response, open(to, "wb") as file:  # noqa: S310 - https only, checked above
        shutil.copyfileobj(response, file)


def fetched(dataset, copy: Path) -> bool:
    """Did MedOmni fetch this copy itself, and is it still exactly the public files that the card names?

    Then the data is open by where it came from, and nobody had to say so. It needs the receipt that `fetch` wrote,
    for exactly the card's addresses and hashes. And one file more, one file less or one other hash, and it is not:
    the copy then holds something that no public address accounts for.
    """
    named = {d.to: {"url": d.url, "sha256": d.sha256} for d in dataset.downloads}
    if not named or not copy.is_dir() or not (copy / RECEIPT).is_file():
        return False
    try:
        receipt = json.loads((copy / RECEIPT).read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return False
    have = {f.relative_to(copy).as_posix() for f in copy.rglob("*") if f.is_file()} - {RECEIPT}
    return receipt == {"files": named} and have == set(named) and all(sha256_file(copy / to) == d["sha256"] for to, d in named.items())


def occurs(values: Iterable[str], copies: Iterable[Path], only: Iterable[str] = ()) -> set[str] | None:
    """Which of these values are in your copy. None means: it could not look everywhere, so nobody knows.

    It reads every file once: text, and text packed with gzip, bzip2 or xz. Any other file, such as a database or a
    Parquet table, can't be searched this way. Then the answer is None and never "not found": a value that was not
    found in half of the data may be in the other half. A moment is written with a space or a T, so both count.

    `only` are the patterns of policy.yaml's `id_files`: the files that list every patient of the dataset. Then those
    files are read and no other, so data that is mostly images or tables can be searched at all. A copy where no file
    matches is not searched, and the answer is None: a pattern that finds nothing says nothing about the data.
    """
    spelled = {s.encode(): v for v in values for s in {v, v.replace(" ", "T"), v.replace("T", " ")}}
    if not spelled:
        return set()
    wanted, found, longest = re.compile(b"|".join(map(re.escape, sorted(spelled, key=len, reverse=True)))), set(), max(map(len, spelled))
    files = _searched(copies, tuple(only))
    if files is None:
        return None
    for file in files:
        with open(file, "rb") as plain:
            start = plain.read(8192)
        packed = gzip.open if start[:2] == b"\x1f\x8b" else bz2.open if start[:3] == b"BZh" else lzma.open if start[:6] == b"\xfd7zXZ\0" else None
        try:
            with (packed or open)(file, "rb") as stream:
                tail, first = b"", True
                while block := stream.read(1 << 24):
                    if first and b"\0" in block[:8192]:
                        return None
                    found |= {spelled[m] for m in wanted.findall(tail + block)}
                    tail, first = block[-longest:], False
        except (OSError, EOFError, lzma.LZMAError):
            return None
        if len(found) == len(set(spelled.values())):
            break
    return found


def _searched(copies: Iterable[Path], only: tuple[str, ...]) -> list[Path] | None:
    """The files to read, in one order. None: a copy holds no file that `only` names, so it was not searched.

    Without `only` that is every file of every copy. With it, the files those patterns name in each copy, and nothing
    else. A pattern reaches no further than the copy, so one that leaves it ("../x", "/etc/x") names no file.
    """
    inside = [p for p in only if not Path(p).is_absolute() and ".." not in Path(p).parts]
    out: list[Path] = []
    for copy in copies:
        copy = Path(copy)
        if not only:
            out += [Path(d) / f for d, _, names in os.walk(copy, followlinks=True) for f in names]
            continue
        root = copy.resolve()
        here = {f for p in inside for f in copy.glob(p) if f.is_file() and root in f.resolve().parents}
        if not here:
            return None
        out += here
    return sorted(out)
