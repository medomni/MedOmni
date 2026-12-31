"""policy.yaml: what one dataset's licence allows, in a form that the privacy rules can read.

Each dataset has a policy.yaml, written once by someone who read the licence. Every benchmark on that dataset follows
it, so no benchmark decides for itself. The file is the one of MedOmni 0.3, and today's four still read. Two things are
new: `ids`, which says what a patient's id looks like, and `id_files`, which says where they are written down.

What a program can't see: whether policy.yaml says what the licence says, whether a model server on your own network
passes the data on to somebody else, and whether `id_files` really names every file that lists a patient. A person
answers for all three.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from medomni.core import Contract, NonEmpty, Slug

Permission = Literal["allow", "conditional", "deny"]  # conditional: only if the user meets the condition it names
Place = Literal["local", "cloud"]


class License(Contract):
    """A licence by its name, and where to read it."""

    id: NonEmpty
    url: NonEmpty


class Routes(Contract):
    """Which models may read the data: one on your own machine or network, or one of a company."""

    local: Permission
    cloud: Permission


class Publish(Contract):
    """What may be made public. A recipe is usually allowed, and a list of patients almost never."""

    schema_: Permission = Field(alias="schema")
    templates: Permission
    recipes: Permission
    id_lists: Permission
    labels: Permission
    per_record_derived: Permission
    samples: Permission


class Use(Contract):
    """What the data may be used for."""

    commercial: bool
    restriction: str | None = None


class DataPolicy(Contract):
    """policy.yaml: what one licence allows, in a form that MedOmni can check."""

    dataset: Slug
    version: NonEmpty
    access: Literal["open", "credentialed"]
    license: License
    modules: dict[str, License] = {}  # parts of the dataset with a licence of their own
    publish: Publish
    routes: Routes
    route_conditions: dict[str, str] = {}  # place -> what the user must do first
    use: Use
    attribution: str | None = None
    ids: tuple[NonEmpty, ...] = ()  # what a patient's id looks like here, as patterns. No recipe may hold one (privacy.py)
    id_files: tuple[NonEmpty, ...] = ()  # the files of your copy that list every patient, as patterns ("participants.tsv")
    sources: tuple[NonEmpty, ...] = Field(min_length=1)  # where the licence says this


def ids(policy: DataPolicy | None) -> tuple[str, ...]:
    """The id patterns of a dataset, with borders that the Core sets itself: no digit before, and none after.

    A policy's own border is not trusted. `\\b` finds no id in `subject_90001234`, because `_` counts as a letter.
    """
    return tuple(rf"(?<!\d)(?:{p.replace(chr(92) + 'b', '')})(?!\d)" for p in (policy.ids if policy else ()))


def id_files(policy: DataPolicy | None) -> tuple[str, ...]:
    """The files of a copy that list every patient of this dataset, as patterns.

    An id form such as four digits also fits a threshold, a code or a year, so the question is not what a number looks
    like but whether it is one of this dataset's patients. These files answer it: a roster, a list of participants.
    Empty means nobody has said, and then every file of the copy is read, which much data does not allow (data.occurs).
    """
    return tuple(policy.id_files) if policy else ()
