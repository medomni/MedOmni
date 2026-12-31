"""No answer in sight: what the agent sees must not give the answer away.

It is one search over a whole set of tasks, because only a comparison tells an answer from the words that every task
has. A file of tests/ or solution/ that is the same in every task, such as test.sh, is no answer. The others are, and
`leaks` looks for them in three ways:

    copy          an answer file is among the agent's files, under any name, packed, or with lines around it
    fixed place   a short answer, such as `died` or 4.4, stands where the answers of other tasks stand in theirs:
                  "Recorded outcome: died". A table of twenty values with the answer among them is no leak, because
                  there the same place holds mostly other values. Finding it is the task.
    tell-tale     something stands in exactly the tasks that share one answer: a word, or the name of a folder

What a program can't see: an answer in other words that differ from task to task, such as a doctor's note that names
the disease, and anything inside an image. And a benchmark may show the answer on purpose, when the task is to copy it
out of a note. Then its authors allow that file by name in benchmark.toml, with the reason.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from medomni.pipeline.review.task import NAME, _files, _same, _text, hidden, visible

TOKEN = re.compile(r"\d+(?:\.\d+)?|[^\W\d_]+")  # a number or a word
#: A fixed place leaks if it holds the task's own answer in at least SURE of the times it is seen, and in ENOUGH tasks.
SURE, ENOUGH = 0.9, 3
#: A tell-tale counts if chance alone gives it less often than CHANCE. Up to DOUBT it is left to a person, with the
#: odds. Above DOUBT it is nothing: chance does that every day, and a report full of it would not be read.
CHANCE, DOUBT = 1e-6, 1e-2
NAMES = "the names of the files"  # a folder called `died` tells as much as a line does

Answer = tuple[str, ...]  # a short answer as its words: ("heart", "failure") or ("4.4",)


def leaks(tasks: Mapping[str, Path], shared: Path | None = None) -> tuple[list[str], list[str]]:
    """What gives the answer away in this set of tasks, and what a person must decide: (problems, not decided).

    `tasks` are the task folders by name, and `shared` the folder that all of them can read.
    """
    answers = _answer_files(tasks)
    places = _Places({n: {a for f in files for a in _short(f)} for n, files in answers.items()})
    tales = _TellTales({n: _key(tasks[n], files) for n, files in answers.items()})
    for_all = [(f"shared/{f.relative_to(shared).as_posix()}", _text(f)) for f in _files(shared)] if shared else []
    copies = []
    for name, folder in tasks.items():  # one task at a time, so that a large set never has to fit in memory
        seen = {f.relative_to(folder).as_posix(): _text(f) for f in visible(folder)}
        same = {_same(f) for f in visible(folder, shared)} - {_same(None)}  # byte for byte, so that a copied image counts too
        copies += [f"{name}: the agent can read {f.relative_to(folder).as_posix()}"
                   for f in answers[name] if _same(f) in same or _inside(f, [*seen.values(), *(text for _, text in for_all)])]
        for where, text in {NAMES: "\n".join(seen), **seen}.items():
            tales.add(name, where, text)
            for line, times in Counter(places.worth(text)).items():
                places.add(name, where, line, times)
    for where, text in for_all:
        for line, times in Counter(text.splitlines()).items():
            named = {w for w in NAME.findall(line) if w in tasks}
            task = named.pop() if len(named) == 1 else None  # a line that names one task is that task's: `stay-007,died`
            if task:
                tales.add(task, where, line.replace(task, ""))
            if places.worth(line):
                places.add(task, where, line, times)
    told, unsure = tales.found()
    return copies + places.found() + told, unsure


def _answer_files(tasks: Mapping[str, Path]) -> dict[str, list[Path]]:
    """The files of tests/ and solution/ of each task, without those that every task has alike."""
    def name(task: str, f: Path) -> str:
        return f.relative_to(tasks[task]).as_posix()

    alike = Counter((name(n, f), _same(f)) for n in tasks for f in hidden(tasks[n]))
    return {n: [f for f in hidden(tasks[n]) if len(tasks) == 1 or alike[name(n, f), _same(f)] < len(tasks)] for n in tasks}


def _key(task: Path, answers: Iterable[Path]) -> bytes:
    """Two tasks share an answer if their answer files are the same, name by name."""
    return hashlib.sha256(b"".join(f.relative_to(task).as_posix().encode() + _same(f) for f in answers)).digest()


def _inside(answer: Path, seen: Iterable[str]) -> bool:
    """Are all lines of this answer file inside one text that the agent sees, such as a copy with a line in front?
    Only for an answer of some length: the line `4.4` alone is in many honest tables."""
    lines = {line.strip() for line in _text(answer).splitlines() if line.strip()}
    return sum(map(len, lines)) >= 16 and any(lines <= {line.strip() for line in text.splitlines()} for text in seen)


def _short(answer: Path) -> set[Answer]:
    """The short answers in one answer file: its one line, or the values of its JSON. An answer under three characters
    never counts, because the letter of a choice is in every multiple-choice question."""
    text = _text(answer).strip() if answer.stat().st_size < 400 else ""
    try:
        todo, values = [json.loads(text)], []
        while todo:
            v = todo.pop()
            todo += v.values() if isinstance(v, dict) else v if isinstance(v, list) else ()
            values += [str(v)] if isinstance(v, str | int | float) and not isinstance(v, bool) else []
    except ValueError:
        values = [text] if len(text.splitlines()) == 1 else []
    return {w for v in values if len(v) >= 3 and (w := _words(v))}


def _words(text: str) -> Answer:
    """The words and numbers of a text, in small letters. 4.40 and 4.4 are the same number. A sign that only looks
    like a digit, such as the raised 6 of 10⁶, is a word: no number can be read from it."""
    return tuple(repr(float(w)) if w[0].isdecimal() else w for w in TOKEN.findall(text.lower()))


@dataclass
class _Place:
    seen: int = 0  # how often the tasks see this place
    held: int = 0  # how often it held the own answer of the task that saw it
    tasks: int = 0  # in how many tasks it did
    last: str | None = None  # the last such task, so that each counts once


class _Places:
    """Fixed places. A slot is a word of a line that is some task's answer, or any number if answers are numbers. A
    place is the line with its slots and numbers taken out, and one of its slots. "Recorded outcome: died" and
    "Recorded outcome: lived" are one place, and its slot holds the own answer every time."""

    def __init__(self, own: Mapping[str, set[Answer]]):
        self.own, self.owners = own, Counter(a for mine in own.values() for a in mine)
        self.first: dict[str, list[Answer]] = {}  # the first word of an answer -> the answers, longest first
        for answer in sorted(self.owners, key=len, reverse=True):
            self.first.setdefault(answer[0], []).append(answer)
        self.numbers = any(len(a) == 1 and a[0][0].isdecimal() for a in self.owners)
        starts = sorted({re.escape(a[0]) for a in self.owners if not a[0][0].isdecimal()})
        quick = [*(starts if len(starts) < 200 else [r"\w"]), *([r"\d"] if self.numbers else [])]
        self.slot = re.compile("|".join(quick), re.IGNORECASE) if quick else None
        self.places: dict[tuple[str, str, int], _Place] = {}

    def worth(self, text: str) -> list[str]:
        """The lines that can hold a slot: one fast look at each, so that a table of a million rows costs little."""
        return [line for line in text.splitlines() if self.slot.search(line)] if self.slot else []

    def add(self, task: str | None, where: str, line: str, times: int = 1) -> None:
        """One line of the file `where` that `task` sees `times` times. None is a line that every task sees."""
        words = [(m.start(), m.end(), _words(m.group())[0]) for m in TOKEN.finditer(line)]
        slots: list[tuple[int, int, Answer]] = []
        at = 0
        while at < len(words):
            answer = next((a for a in self.first.get(words[at][2], ()) if tuple(w[2] for w in words[at:at + len(a)]) == a), None)
            if answer or (self.numbers and words[at][2][0].isdecimal()):
                slots.append((words[at][0], words[at + len(answer or " ") - 1][1], answer or (words[at][2],)))
            at += len(answer or " ")
        rest, end = [], 0
        for start, stop, _ in slots:
            rest.append(line[end:start])
            end = stop
        shape = re.sub(r"\d+", "#", "@".join([*rest, line[end:]]).lower())
        for n, (_, _, answer) in enumerate(slots):
            place = self.places.setdefault((where, shape, n), _Place())
            if task is None:  # every task sees it, and it holds the own answer of those that have this answer
                place.seen += times * len(self.own)
                place.held += times * self.owners[answer]
                place.tasks += self.owners[answer]
            else:
                place.seen += times
                if answer in self.own[task]:
                    place.held, place.tasks, place.last = place.held + times, place.tasks + (place.last != task), task

    def found(self) -> list[str]:
        leaking: dict[str, int] = {}
        for (where, _, _), place in self.places.items():
            if place.tasks >= ENOUGH and place.held >= SURE * place.seen:
                leaking[where] = max(leaking.get(where, 0), place.tasks)
        return [f"{where}: the answer stands at a fixed place, in {n} tasks" for where, n in sorted(leaking.items())]


@dataclass
class _Sign:
    where: str  # a file it is in
    tasks: int = 0  # in how many tasks it is
    marks: int = 0  # the sum of their marks: two signs are in the same tasks if count and sum are the same
    last: str | None = field(default=None, repr=False)


class _TellTales:
    """Tell-tales. A sign is a word, a number or a whole line. One that is in exactly the tasks that share an answer
    tells that answer. Among n tasks, one of m signs that are in k tasks falls on a given group of k with a chance of
    m / C(n, k). Twelve tasks can rarely show that; a few dozen can."""

    def __init__(self, answer: Mapping[str, bytes]):
        self.answer = answer  # task -> what stands for its answer
        self.mark = {n: int.from_bytes(hashlib.sha256(n.encode()).digest()[:8], "big") for n in answer}
        self.signs: dict[tuple[str, str], _Sign] = {}  # (kind, text) ->

    def add(self, task: str, where: str, text: str) -> None:
        low = text.lower()
        words = (("number" if w[0].isdecimal() else "word", w) for w in set(TOKEN.findall(low)))
        for sign in {*(("line", line.strip()) for line in low.splitlines()), *words}:
            found = self.signs.setdefault(sign, _Sign(where))
            if found.last != task:
                found.tasks, found.marks, found.last = found.tasks + 1, found.marks + self.mark[task], task

    def found(self) -> tuple[list[str], list[str]]:
        exactly = {(s.tasks, s.marks): (kind, s.where) for (kind, _), s in self.signs.items()}
        as_often = Counter((kind, s.tasks) for (kind, _), s in self.signs.items())
        groups: dict[bytes, list[str]] = {}
        for task, answer in self.answer.items():
            groups.setdefault(answer, []).append(task)
        chance, places = 1.0, set[str]()
        for group in groups.values():  # over all groups: a word on the died and another on the lived is less of a chance than one
            kind, where = exactly.get((len(group), sum(self.mark[n] for n in group)), ("", ""))
            if where and 1 < len(group) < len(self.answer):
                chance *= as_often[kind, len(group)] / math.comb(len(self.answer), len(group))
                places.add(where)
        said = [f"{where}: something stands in exactly the tasks that share one answer" for where in sorted(places)]
        if chance < CHANCE:
            return said, []
        odds = f". With {len(self.answer)} tasks that can be chance (1 in {round(1 / chance):,}), so a person looks"
        return [], [s + odds for s in said] if chance < DOUBT else []
