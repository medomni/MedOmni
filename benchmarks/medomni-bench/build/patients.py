"""For any benchmark about patients: choose them by rules, and write what an agent may see.

The benchmark brings three kinds of rules, which a doctor can read:

    cohorts/<name>.yaml   who is in, when the question is asked, and how many with and without the label
    labels.yaml           what counts as yes, and which codes would give the answer away
    evidence.yaml         which tables of the record the agent gets
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from medomni.pipeline.contracts import load
from medomni.pipeline import data
from medomni.pipeline.construct.build import checks, content, evidence
from medomni.pipeline.construct.build.contracts import (Cohort, EvidenceRules, LabelLibrary, TaskTemplate,
                                                        V1DatasetConfig)
from medomni.pipeline.construct.build.pool import (Pair, draw, event_subjects, file_checker, pool, read_events,
                                                   source_ids)


class Patient(NamedTuple):
    """One patient at one moment. Nothing here says which patient of the hospital it is."""

    until: datetime | None  # the moment of the prediction: nothing after it is shown
    truth: int
    tables: dict[str, list[list[str]]]  # table -> its rows, the first one with the column names

    def files(self) -> dict[str, str]:
        """The record as CSV files."""
        out = {}
        for name, rows in self.tables.items():
            text = io.StringIO()
            csv.writer(text, lineterminator="\n").writerows(rows)
            out[f"{name}.csv"] = text.getvalue()
        return out


def choose(recipe, dataset: str, rules: Path, *, cohort: str, label: str, metric: str = "auc") -> Iterator[Patient]:
    """The chosen patients, always the same ones in the same order.

    Stops if there are too few patients, if a record holds its own answer or a row from after the moment, or if a
    patient's id is left in it.
    """
    package, raw = data.package(dataset), recipe.data / dataset
    pair = _pair(package, rules, cohort, label, metric)
    events_file = data.events_file(recipe, dataset)
    everyone = source_ids(pair, event_subjects(events_file))
    found = pool(pair, read_events(events_file, everyone), everyone)
    chosen = draw(found, file_checker(pair, raw, data.kept(recipe)))
    specs = content.table_specs(pair)
    tables = evidence.read_tables(specs, [t for t in pair.evidence.tables if t in specs], raw, set(chosen))
    records = content.records(found, chosen, raw, tables)
    problems = _forgotten(pair, specs, records) + checks.leak(pair, records, specs) + checks.eligible(found, chosen) + checks.events_ahead(found, chosen) + checks.enough_patients(found, chosen)[0]
    if problems:
        raise ValueError(f"{dataset}, {cohort}: {'; '.join(problems[:5])}")
    for p in chosen:
        yield Patient(datetime.fromisoformat(records[p]["prediction_time"]) if records[p]["prediction_time"] else None, int(found.patients[p].answers[label]), _nameless(p, records[p]["tables"], specs))


def _forgotten(pair: Pair, specs: dict, records: dict) -> list[str]:
    """What a missing line in evidence.yaml would give away. Forgetting a rule must stop the build, never leak.

    Every table whose rows have a time needs a rule about time, and no table may hold a code that gives the answer away,
    also when its rule doesn't say `drop: guard`.
    """
    codes, _ = evidence.guard_of(pair)
    out = [f"label {t.name} is read from a code, but doesn't say which codes give it away (`guard`)" for t in pair.template.targets if pair.rule(t.label).exists and not pair.rule(t.label).guard.codes]
    for name, rule in pair.evidence.tables.items():
        spec = specs[name]
        if (spec.time or spec.time_from) and not (rule.time or rule.time_from or rule.skip_index_visit):
            out.append(f"evidence.yaml has no rule about time for table {name}, so it would show what happens later")
        if any(evidence.drops(spec, dict(zip(r["tables"][name]["head"], row)), codes) for r in records.values() if name in r["tables"] for row in r["tables"][name]["rows"]):
            out.append(f"table {name} shows a code that gives the answer away; add `drop: guard`")
    return out


def _nameless(person: str, tables: dict, specs: dict) -> dict:
    """The tables without the patient's id, and with the stays numbered 1, 2, 3."""
    stays, out = {}, {}
    for name, t in tables.items():
        spec, head = specs[name], t["head"]
        keep = [i for i, c in enumerate(head) if c != spec.subject]
        rows = [[str(stays.setdefault(r[i], len(stays) + 1)) if head[i] == spec.visit and r[i] else r[i] for i in keep] for r in t["rows"]]
        if any(cell == person for r in rows for cell in r):
            raise ValueError(f"table {name} has the patient's id in another column too")
        out[name] = [[head[i] for i in keep], *rows]
    return out


def _pair(package: Path, rules: Path, cohort: str, label: str, metric: str) -> Pair:
    """The rules in the form today's engine wants. It asks for a whole question, of which it uses only the target here."""
    name = f"{package.name}_rules"
    template = TaskTemplate.model_validate({
        "template_id": name, "dataset": package.name, "authors": ({"name": "-"},), "input": {"tables": ()},
        "targets": ({"name": label, "label": f"{package.name}:{label}", "metric": metric},),
        "agent": {"statement": "-", "instruction": "-", "submission_path": "-", "environment": {"cpus": 1, "memory_mb": 256, "allow_internet": False, "agent_timeout_sec": 1, "verifier_timeout_sec": 1}}})
    return Pair(f"{name}@{cohort}", package, template, load(rules / f"cohorts/{cohort}.yaml", Cohort), cohort, load(rules / "labels.yaml", LabelLibrary),
                load(package / "dataset.yaml", V1DatasetConfig), load(rules / "evidence.yaml", EvidenceRules))
