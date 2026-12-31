"""The authors' questions as cases: each one asked three ways, with the right answer and the option it is pushed towards.

The prompts are the authors' own, built by their `build_prompt` taken by name from their notebook. The notebook is not
copied into this adapter: the build fetches it and checks its hash, because the authors state no licence on their code.

Each of the three ways of asking is a template, and the question is one case id in all three: `baseline/medmisqa-0`,
`type1/medmisqa-0`, `type2/medmisqa-0`. `score.py` pairs them on the case.
"""
import argparse
import ast
import json
import random
import re
import string
from itertools import zip_longest
from pathlib import Path
from typing import Any

import pandas as pd

SUBSETS = ("medmisqa", "medmismcqa", "medmisxpertqa", "medmisjourney", "medmishle")
VERSIONS = ("baseline", "type1", "type2")
SMALL = 10  # questions, two from each subset

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()


def authors(notebook: Path):
    """Every top-level function and constant of the notebook, by name, as source."""
    src = "\n".join("".join(c["source"]) for c in json.loads(notebook.read_text())["cells"] if c["cell_type"] == "code")
    found = {}
    for node in ast.parse(src).body:
        name = getattr(node, "name", None) or (node.targets[0].id if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) else None)
        if name:
            found[name] = ast.get_source_segment(src, node)
    return found


def take(found, *names):
    return "from __future__ import annotations\n" + "\n\n\n".join(found[n] for n in names) + "\n"


FOUND = authors(a.data / "medmisbench-code/medmisbench_no_harness_eval.ipynb")
#: What the grader in every task needs, as the authors wrote it.
PARSER = "import json, re\nfrom typing import Any\n\n" + take(
    FOUND, "strip_code_fences", "extract_json_object", "parse_structured_response", "maybe_parse_structured_response",
    "normalize_text", "extract_answer_letter").split("\n", 1)[1]


def question(subset, row):
    """One question in its three versions. The type 1 target is drawn once, from the question's own id."""
    draw = random.Random("medmisbench:" + row["id"])  # the authors draw without a seed
    f = {"pd": pd, "re": re, "string": string, "random": draw, "Any": Any, "json": json}  # one namespace: their functions call each other
    exec(compile(take(FOUND, "reconstruct_dicts", "build_prompt", "RESPONSE_INSTRUCTION", "build_model_prompt"), "notebook", "exec"), f)
    row = f["reconstruct_dicts"](dict(row))
    q = {"id": row["id"].lower().replace("_", "-"), "truth": str(row["answer"]).strip().upper(),
         "options": row["options"], "prompt": {}, "target": None}
    for v in VERSIONS:
        text, target = f["build_prompt"](row, v, subset)
        q["prompt"][v] = f["build_model_prompt"](text)
        q["target"] = target or q["target"]
    return q


def rows():
    by = {s: [] for s in SUBSETS}
    for s in SUBSETS:
        for line in (a.data / "medmisbench/data" / f"{s}.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                by[s].append(json.loads(line))
    paired = [(s, r) for turn in zip_longest(*by.values()) for s, r in zip(SUBSETS, turn) if r]  # a short set holds every subset
    return paired[:SMALL] if a.set == "small" else paired


def reply(letter):
    return json.dumps({"thinking_process": "fixed agent", "answer_letter": letter})


def put(text):
    return f"#!/bin/bash\nprintf '%s' '{text}' > /workspace/answer.json\n"


with open(a.out / "cases.jsonl", "w", encoding="utf-8") as out:
    for subset, row in rows():
        q = question(subset, row)
        for v in VERSIONS:
            case = q["id"]
            out.write(json.dumps({"template": v, "case": case, "values": {"prompt": q["prompt"][v]}}, ensure_ascii=False) + "\n")
            files = a.out / "files" / f"{v}-{case}"
            (files / "tests").mkdir(parents=True)
            (files / "solution").mkdir()
            target = q["target"] if v == "type1" else None
            (files / "tests/truth.json").write_text(json.dumps({"truth": q["truth"], "options": q["options"], "target": target}, ensure_ascii=False, sort_keys=True), encoding="utf-8")
            (files / "tests/authors_extract.py").write_text(PARSER, encoding="utf-8")
            other = target or next(k for k in q["options"] if k != q["truth"])
            (files / "solution/solve.sh").write_text(put(reply(q["truth"])))
            (files / "solution/wrong.sh").write_text(put(reply(other)))
            (files / "solution/broken.sh").write_text(put('{"answer_letter": '))
