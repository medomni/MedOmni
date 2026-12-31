"""Promise 1 of a recipe: it is clean. It holds no licensed data, so that anyone may have it.

MedOmni 0.3 runs a check like this over the whole repository before every push. Here it reads one recipe, so a lab can
run it on its own folder too, before it shares anything. A recipe is made of text that a person can read. So first,
every file must be such a text:

    a link, a compiled file     refused: nobody reads them
    a data file                 by the kind of file
    not text                    it can't be searched, so a person must look at it and allow it by name

Then it searches the text for four things:

    a patient's id              by what an id looks like in each dataset, in the file and in its name
    a table of values           many bare numbers in a row, in whatever kind of file
    packed data                 a very long word, or many lines without a space, such as base64
    a value from the data       a time or a long number that is also in your copy of the data

The Core knows no dataset. So the patterns of an id come from each dataset's policy.yaml, and the Pipeline looks the
values up in the data: `distinctive` says what to look for, and `problems` gets back what was found. With the data at
hand, what only looks like an id and is not in the data, such as a seed or the number of a paper, is no problem.

What a program can't see: a patient described in words, labels typed as words, or an id written in another form. So a
person reads a recipe before it is published. This check finds carelessness, not a determined cheat.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from pathlib import Path

#: Files that usually hold records, recordings or images.
DATA = {".edf", ".bdf", ".dat", ".hea", ".atr", ".dcm", ".h5", ".hdf5", ".npz", ".npy", ".parquet", ".vital", ".mat", ".pt",
        ".pth", ".pkl", ".csv", ".tsv", ".jsonl", ".gz", ".zst", ".zip", ".sqlite", ".duckdb"}
#: 24 bare numbers in a row. A question or a rule has words between its numbers, and a column of labels has none.
#: It may only start where a number starts, so that a number of 40,000 digits is read once and not once per digit.
TABLE = re.compile(rb"(?<![\w.+-])(?:[-+]?\d+(?:\.\d+)?(?:[\s,;|\[\]()]+|$)){24,}")
#: 200 characters without a space, unless it is an address; or 8 lines of 60 without one. Words and code have spaces.
PACKED = re.compile(rb"(?<!\S)(?![\"'(<]?\w{2,12}://)\S{200,}|(?:^[\w+/=-]{60,}\r?\n){8,}", re.MULTILINE)
#: What is unlikely to be the same by chance: a moment to the minute, or a number of 7 digits or more.
DISTINCTIVE = re.compile(rb"\d{4}-\d\d-\d\d[ T]\d\d:\d\d|(?<![\w.])\d{7,}(?![\w.])")


def problems(recipe: Path, ids: Iterable[str] = (), allowed: Mapping[str, str] | None = None,
             in_data: Iterable[str] | None = None) -> list[str]:
    """What in this folder may be licensed data. It names the file, and never repeats what it found there.

    `ids` say what a patient's id looks like, one pattern per dataset. `in_data` are the values of `distinctive` that
    the Pipeline found in the data; without it, nobody has looked, and everything that looks like an id counts.
    `allowed` names files that a person has looked at, each with the reason why it isn't licensed data.
    """
    patterns, out = [re.compile(i.encode()) for i in ids], []
    found = None if in_data is None else {v.encode() for v in in_data}
    for name, file in _files(recipe, allowed or {}):
        why = _kind(file) or _search(name.encode(), _read(file), patterns, found)
        if why:
            out.append(f"{name} {why}")
    return out


def distinctive(recipe: Path, allowed: Mapping[str, str] | None = None, ids: Iterable[str] = ()) -> set[str]:
    """The values in this folder that the Pipeline should look up in the data. Most recipes have none."""
    patterns = [DISTINCTIVE, *(re.compile(i.encode()) for i in ids)]
    texts = [name.encode() + b"\n" + _read(file) for name, file in _files(recipe, allowed or {}) if not _kind(file)]
    return {m.group().decode() for text in texts for p in patterns for m in p.finditer(text)}


def _kind(file: Path) -> str:
    """Why this file can't be searched at all, or nothing if it is a text."""
    if file.is_symlink():
        return "is a link"
    if file.suffix.lower() == ".pyc":
        return "is a compiled file; a recipe holds only what a person can read"
    if file.suffix.lower() in DATA:
        return "is a data file"
    content = _read(file)
    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return "is not text, so it can't be checked; if a person has looked at it, allow it by name"
    return "is not text, so it can't be checked; if a person has looked at it, allow it by name" if b"\0" in content else ""


def _search(name: bytes, content: bytes, patterns: list[re.Pattern[bytes]], found: set[bytes] | None) -> str:
    like_ids = {m.group() for p in patterns for text in (content, name) for m in p.finditer(text)}
    if like_ids if found is None else like_ids & found:
        return "holds something that looks like a patient's id"
    if TABLE.search(content):
        return "holds a table of values"
    if PACKED.search(content):
        return "holds a very long word or lines without a space, as packed data does"
    if found and found & set(DISTINCTIVE.findall(content)):
        return "holds a value that is also in the data"
    return ""


def _read(file: Path) -> bytes:
    return b"" if file.is_symlink() else file.read_bytes()


def _files(recipe: Path, allowed: Mapping[str, str]) -> list[tuple[str, Path]]:
    """Every file of the recipe by name, but those a person allowed with a reason. Folders that are links are not entered."""
    files = sorted(p for p in recipe.rglob("*") if p.is_symlink() or p.is_file())
    return [(f.relative_to(recipe).as_posix(), f) for f in files if not allowed.get(f.relative_to(recipe).as_posix())]
