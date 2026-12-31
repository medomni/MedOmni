"""The steps of cases.py that need DuckDB and pandas. They run in the tests' image: database | tasks <set>

The authors' own scripts do the work, unchanged: they build the database, sample the patients and work out the answers.
"""
import contextlib
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

CODE, DEMO, CREATE = Path("/code"), Path("/demo"), Path("/mimic-code/create.sql")
CACHE, OUT, TEMPLATES = Path("/cache"), Path("/out"), Path("/templates")
#: The authors take 200 patients for each question, 20 of them for training. The demo has 100 patients, so this is a tenth.
PATIENTS, TRAINING = 20, 2
#: In the authors' repository, but missing from the list of tables their script builds.
FORGOTTEN = ("medication/arb.sql", "treatment/code_status.sql")


def database(to=CACHE, home=Path("/tmp/home")):
    """raw.duckdb, which the agent sees; and the questions with their answers, from the tables the agent does not see."""
    home.mkdir()
    (home / ".duckdbrc").write_text("SET threads=1;\n")  # with several, rows that tie change from build to build
    os.environ["HOME"] = str(home)
    code = home / "code"
    shutil.copytree(CODE, code)
    (code / "mimic-iv/buildmimic/postgres").mkdir()
    shutil.copyfile(CREATE, code / "mimic-iv/buildmimic/postgres/create.sql")
    build = [sys.executable, code / "scripts/build_demo_db.py", "--mimic-demo-dir", DEMO, "--output"]

    def run(*args, cwd):
        done = subprocess.run(list(map(str, args)), cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if done.returncode:
            sys.exit(f"codeclinic: {done.stdout}")

    run(*build, home / "raw.duckdb", "--skip-derived", cwd=code / "mimic-iv/buildmimic/duckdb")
    run(*build, home / "all.duckdb", cwd=code / "mimic-iv/buildmimic/duckdb")
    run("duckdb", home / "all.duckdb", *(f".read {f}" for f in FORGOTTEN), cwd=code / "mimic-iv/concepts_duckdb")

    import duckdb
    sys.path.insert(0, str(code / "scripts"))
    import generate_concept_datasets as authors
    authors.DATA_DIR = str(home / "data")
    authors.N_PER_VARIANT, authors.N_TRAIN_PER_VARIANT = [PATIENTS] * 5, [TRAINING] * 5
    with duckdb.connect(str(home / "all.duckdb"), read_only=True, config={"threads": 1}) as con:
        for concept in authors.ALL_CONCEPTS:
            with contextlib.redirect_stdout(io.StringIO()):
                made = authors.generate_dataset(concept, con)
            if made["test"] != 5 * (PATIENTS - TRAINING):
                sys.exit(f"codeclinic: {concept['name']} has {made['test']} questions")
    shutil.rmtree(to / "data", ignore_errors=True)
    shutil.copyfile(home / "raw.duckdb", to / "raw.duckdb")
    shutil.copytree(home / "data", to / "data")  # last: it says that both are whole


def reply(label):
    """The right answer as the authors' code reads it: plain digits, or None where the record holds no value."""
    value = float(label or "nan")
    return "None" if value != value else repr(value) if "e" not in repr(value) else f"{value:.12f}"


def questions():
    """Every test question: (template, case, its row, the type of question)."""
    for about in sorted(TEMPLATES.glob("*/about.toml")):
        name = tomllib.loads(about.read_text())["concept"]
        with open(CACHE / f"data/MIMICIV_{name}_dataset/{name}.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        order = list(dict.fromkeys(r["question"] for r in rows))
        seen = dict.fromkeys(order, 0)
        for r in rows:
            if r["split"] == "test":
                seen[r["question"]] += 1
                yield about.parent.name, f"q{order.index(r['question']) + 1}-{seen[r['question']]:02d}", r


def small(every, levels):
    """One question for each level and type, each of another concept where there is one. Not one that silence answers."""
    kinds, used = {}, set()
    for t, c, r in every:
        if abs(float(r["gt_label"] or "nan")) >= 0.01:
            kinds.setdefault((levels[t], r["question_type"]), []).append((t, c, r))
    for kind in sorted(kinds, key=lambda k: (len({t for t, *_ in kinds[k]}), k)):  # the rarest kind chooses first
        pick = next((x for x in kinds[kind] if x[0] not in used), kinds[kind][0])
        used.add(pick[0])
        yield pick


def tasks(which):
    levels = {p.parent.name: tomllib.loads(p.read_text())["level"] for p in TEMPLATES.glob("*/about.toml")}
    listed = (CODE / "run_zeroshot_eval.sh").read_text()
    theirs = {c.replace("_", "-"): n for n in (1, 2, 3) for c in re.search(rf"^LEVEL{n}_CONCEPTS=\((.*?)\)", listed, re.S | re.M)[1].split()}
    if levels != theirs:
        sys.exit("codeclinic: the templates are not the authors' concepts and levels")
    system, user = ((CODE / f"prompts/qa_{x}_prompt.txt").read_text().rstrip("\n") for x in ("system", "user"))
    chosen = list(questions())
    if which == "small":
        chosen = sorted(small(chosen, levels), key=lambda x: x[:2])
    with open(OUT / "cases.jsonl", "w") as cases:
        for template, case, row in chosen:
            ids = {k: int(row[k]) for k in ("subject_id", "hadm_id", "stay_id")}
            asked = user.format(qa_question=row["question"], verdict_format="VERDICT: <number>", func_info="", **ids)
            cases.write(json.dumps({"template": template, "case": case, "values": {"system": system, "user": asked}}) + "\n")
            files = OUT / "files" / f"{template}-{case}"
            (files / "solution").mkdir(parents=True)
            (files / "tests/authors/prompts").mkdir(parents=True)
            with open(files / "tests/row.csv", "w", newline="") as f:
                table = csv.DictWriter(f, list(row))
                table.writeheader()
                table.writerow(row)
            for name in ("qa_eval.py", "duckdb_session.py", "llm_client.py", "vllm_server.py", "prompts/qa_system_prompt.txt", "prompts/qa_user_prompt.txt"):
                shutil.copyfile(CODE / name, files / "tests/authors" / name)
            (files / "solution/solve.sh").write_text(f"#!/bin/bash\necho 'VERDICT: {reply(row['gt_label'])}' > /workspace/answer.txt\n")
    (OUT / "score/levels.json").write_text(json.dumps(levels))
    (OUT / "shared").mkdir(exist_ok=True)
    shutil.copyfile(CACHE / "raw.duckdb", OUT / "shared/mimic-iv-demo.duckdb")
    shutil.copyfile(CODE / "duckdb_session.py", OUT / "shared/duckdb_session.py")


if __name__ == "__main__":
    database() if sys.argv[1] == "database" else tasks(sys.argv[2])
