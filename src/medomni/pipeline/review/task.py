"""Review of a built task: does it show a date from the future, or name this machine?

These are searches for an author, not rules of the Core. They guess, so they stop no build: see review/__init__.py.
It reads a finished task folder, the same one that Harbor gets, so it works for every builder:

    later    a task that predicts shows a date after the moment of the prediction
    named    the task names a folder of this machine or today's date, so another lab would get other tasks

Which files are answers is not the builder's word: every file under tests/ and solution/ is one. The moment of the
prediction is the builder's word, because only its authors know it.

What a program can't see: an answer in other words, such as a doctor's note that names the disease; a date written in
another way than WHEN knows, such as hours since arrival; a wrong moment of prediction; and anything inside an image or
a recording. `unread` lists
the files it could not read. So a person reads a sample of tasks before a benchmark is accepted.
"""
from __future__ import annotations

import bz2
import gzip
import hashlib
import io
import lzma
import re
import tarfile
import zipfile
from collections.abc import Iterable, Mapping
from datetime import date, datetime
from pathlib import Path
from typing import Any

PARTS = ("task.toml", "instruction.md", "environment", "tests/test.sh")  # what Harbor needs of a task
HIDDEN = ("tests", "solution")  # the folders that the agent never sees
PLACES = ("task.toml", "instruction.md", "environment", *HIDDEN)  # all that a task is made of
#: A date as 2180-07-23, 2180/07/23 or 21800723T1405, with a time behind it or in the next column of a table.
WHEN = re.compile(r"(?<!\d)(\d{4})([-/]?)(\d\d)\2(\d\d)"  # the day, with the same sign twice or none
                  r"(?:(?:[ T]|\s*[,;\t|]\s*)(\d\d):?(\d\d)(?::?(\d\d))?)?(?![\d:])")
#: The rules of this file by name. A report and a build file every problem under one of them.
WHOLE, NO_ANSWER, NO_FUTURE, SAME = "A whole task", "No answer in sight", "Nothing from the future", "Names this machine"
NAME = re.compile(r"[\w.\-]+")  # what the name of a task may look like inside a line
MOST = 1 << 30  # bytes unpacked of one file. Beyond that it counts as not read, and `unread` names it


def problems(task: Path, *, answers: Iterable[str] = (), until: datetime | None = None, private: Iterable[str] = ()) -> dict[str, list[str]]:
    """What looks wrong with one built task, under the name of the search that found it.

    `answers` are more files that give the answer away, beside tests/ and solution/. `until` is the moment of the
    prediction, and `private` the folders of this machine. "No answer in sight" needs the whole set: see answers.py.
    """
    answers = tuple(answers)
    missing = [f"no {p}" for p in PARTS if not (task / p).exists()] + extra(task)
    gone = [f"{a} is named as an answer file, and isn't there" for a in answers if not (task / a).is_file()]
    if missing or gone:
        return {WHOLE: missing or gone}
    return {WHOLE: [], NO_FUTURE: later(task, until), SAME: named(task, private)}


def extra(task: Path) -> list[str]:
    """A task is made of five places, and each has a reader: the agent reads instruction.md and environment/, the
    tests read tests/, and solution/ is for the check of the task itself. Anything else has no known reader, so no
    rule here could say whether the agent sees it. It is refused."""
    return [f"{f.name} is in the task, and outside {', '.join(PLACES)}" for f in sorted(task.iterdir()) if f.name not in PLACES]


def visible(task: Path, shared: Path | None = None) -> list[Path]:
    """The files the agent can read: the question, everything in environment/, and the folder that all tasks share.

    This is the one answer to "what does the agent see". Every rule below asks it, so no two rules can disagree.
    """
    return [task / "instruction.md", *_files(task / "environment"), *(_files(shared) if shared else ())]


def hidden(task: Path) -> list[Path]:
    """The files that give the answer away: all of tests/ and solution/."""
    return sorted(f for folder in HIDDEN for f in _files(task / folder))


def later(task: Path, until: datetime | None) -> list[str]:
    """Nothing the agent sees may carry a date after the moment of the prediction.

    A task that states no moment is not checked: the Pipeline reports that, so that a person knows.
    """
    if until is None:
        return []
    moment = until.replace(tzinfo=None)  # the dates in a file say no time zone, so the moment is read the same way
    return [f"{file.relative_to(task).as_posix()} shows a date after the moment of the prediction"
            for file in visible(task) if any(_after(found, moment) for found in WHEN.findall(_text(file)))]


def undated(task: Path) -> bool:
    """Does the agent see no date that `later` can read? Then `later` has checked nothing, whatever the task shows."""
    return not any(WHEN.search(_text(f)) for f in visible(task))


def named(task: Path, private: Iterable[str]) -> list[str]:
    """No file of a task names something of this machine or of today: a folder, the machine's name, the date of the
    build. It says where you keep your data, and it makes your tasks differ from everybody else's."""
    private = [p for p in private if p]
    return [f"{f.relative_to(task).as_posix()} names something of this machine or of today"
            for f in _files(task) if any(p in _text(f) for p in private)]


def shared(folder: Path, until: Mapping[str, datetime | None], private: Iterable[str]) -> dict[str, list[str]]:
    """What is wrong with a folder that every task of a set can read, such as one large table: the same rules as for a
    task's own files, by rule. `until` is each task's moment of prediction. A line that names one task is read at that
    task's moment, and any other line at the earliest moment of the set."""
    private, moments = [p for p in private if p], {n: u.replace(tzinfo=None) for n, u in until.items() if u}
    found: dict[str, list[str]] = {NO_FUTURE: [], SAME: []}
    for f in _files(folder):
        text, name = _text(f), f.relative_to(folder.parent).as_posix()
        for line in text.splitlines() if moments else ():
            named_ = {w for w in NAME.findall(line) if w in until}
            moment = moments.get(named_.pop()) if len(named_) == 1 else min(moments.values())
            if moment and any(_after(when, moment) for when in WHEN.findall(line)):
                found[NO_FUTURE].append(f"{name} shows a date after the moment of the prediction")
                break
        if any(p in text for p in private):
            found[SAME].append(f"{name} names something of this machine or of today")
    return found


def unread(task: Path) -> list[str]:
    """The agent's files that could not be read as text, such as an image. No check above has looked inside them."""
    return [f.relative_to(task).as_posix() for f in visible(task) if f.stat().st_size and _unpacked(f.read_bytes()) is None]


def _after(found: tuple[str, ...], moment: datetime) -> bool:
    """Is this date later? One without a time counts when its day is later. What only looks like a date, such as
    2180-13-45, is none."""
    year, dash, month, day, hour, minute, second = found
    if not dash and not hour:  # eight digits alone are a number, not a date
        return False
    try:
        if not hour:
            return date(int(year), int(month), int(day)) > moment.date()
        return datetime(int(year), int(month), int(day), int(hour), int(minute), int(second or 0)) > moment
    except ValueError:
        return False


def _files(folder: Path) -> list[Path]:
    return sorted(f for f in folder.rglob("*") if f.is_file()) if folder.is_dir() else []


def _same(file: Path | None) -> bytes:
    """A hash of a file's content without its blanks and line ends. None stands for an empty file."""
    content = b"" if file is None else file.read_bytes()
    return hashlib.sha256(b" ".join(content.split())).digest()


def _text(file: Path) -> str:
    """A file as text, whatever it is packed in. Nothing for a file that isn't text: `unread` names those."""
    return (_unpacked(file.read_bytes()) or b"").decode("utf-8", errors="replace")


def _unpacked(content: bytes, depth: int = 3) -> bytes | None:
    """The text inside: of a plain file, of one packed with gzip, bzip2 or xz, and of every file in a zip or a tar.
    It is read to the end. None means that nobody could look inside: an image, a broken archive, or more than MOST."""
    try:
        if content[:2] == b"\x1f\x8b" or content[:3] == b"BZh" or content[:6] == b"\xfd7zXZ\0":
            opener = gzip.open if content[:2] == b"\x1f\x8b" else bz2.open if content[:3] == b"BZh" else lzma.open
            with opener(io.BytesIO(content)) as packed:
                inner = packed.read(MOST + 1)
            return _unpacked(inner, depth - 1) if depth and len(inner) <= MOST else None
        if content[:4] == b"PK\x03\x04" or content[257:262] == b"ustar":
            if not depth:
                return None
            if content[:4] == b"PK\x03\x04":
                with zipfile.ZipFile(io.BytesIO(content)) as box:
                    if sum(i.file_size for i in box.infolist()) > MOST:
                        return None
                    members = [box.read(i) for i in box.infolist() if not i.is_dir()]
            else:
                with tarfile.open(fileobj=io.BytesIO(content)) as box:
                    files = [m for m in box.getmembers() if m.isfile()]
                    if sum(m.size for m in files) > MOST:
                        return None
                    members = [box.extractfile(m).read() for m in files]  # type: ignore[union-attr]
            inside = [_unpacked(m, depth - 1) for m in members]
            return None if any(i is None for i in inside) else b"\n".join(i for i in inside if i is not None)
    except (OSError, EOFError, ValueError, zipfile.BadZipFile, tarfile.TarError, lzma.LZMAError):
        return None
    if content[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return content.decode("utf-16", errors="replace").encode()
    return None if b"\0" in content[:8192] else content
