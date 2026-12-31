"""The steps of cases.py that need DuckDB. They run in the task's image: parquet <table> | derived | tasks <name>..."""
import json
import os
import re
import shutil
import sys
from pathlib import Path

import duckdb

UP = Path("/adapter/upstream")
SQL = UP / "derived/mimic_iv"
TABLES, MOUNTED, OUT = Path("/tables"), Path("/m4_data/parquet/mimic-iv"), Path("/out")
ORDER = re.findall(r"^\.read\s+(\S+)", (SQL / "duckdb.sql").read_text(), re.M)  # the authors' order


def database(path, tables, limits="SET threads=8; SET memory_limit='32GB'"):
    """The database `m4 init` makes: one view per Parquet file, no rows inside."""
    con = duckdb.connect(path)
    con.execute(f"{limits}; SET temp_directory='/tmp/duck'")
    for schema in ("hosp", "icu"):
        con.execute(f"CREATE SCHEMA mimiciv_{schema}")
        for f in sorted((tables / schema).glob("*.parquet")):
            con.execute(f"CREATE VIEW mimiciv_{schema}.{f.stem} AS SELECT * FROM read_parquet('{f}')")
    return con


def parquet(table):
    """With the authors' statement (src/m4/data_io.py, _copy_csv_to_parquet)."""
    to = TABLES / f"{table}.parquet"
    con = duckdb.connect()
    con.execute("SET threads=8; SET memory_limit='16GB'; SET temp_directory='/tmp/duck'")
    con.execute(f"""COPY (SELECT * FROM read_csv_auto('/raw/{table}.csv.gz', sample_size=-1, auto_detect=true,
        nullstr=['', 'NULL', 'NA', 'N/A', '___'], ignore_errors=false)) TO '{to}.part' (FORMAT PARQUET, COMPRESSION ZSTD)""")
    os.replace(f"{to}.part", to)


def derived():
    """Every helper table of the authors, as one Parquet file each.

    Their SQL keeps an arbitrary row when several share a time (blood gases, for example), so each run differs in a few
    rows. One thread keeps that to a minimum, and every set and every answer uses this one copy.
    """
    part = TABLES / "derived.part"
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir()
    con = database("/tmp/work.duckdb", TABLES, "SET threads=1; SET memory_limit='64GB'")
    con.execute("CREATE SCHEMA mimiciv_derived")
    for rel in ORDER:
        con.execute((SQL / rel).read_text())
        con.execute(f"COPY mimiciv_derived.{Path(rel).stem} TO '{part}/{Path(rel).stem}.parquet' (FORMAT PARQUET, COMPRESSION ZSTD)")
    con.close()
    part.rename(TABLES / "derived")


def needed(sql, seen):
    for t in re.findall(r"mimiciv_derived\.(\w+)", re.sub(r"--.*", "", sql)):
        if t in STEPS and t not in seen:
            seen.add(t)
            needed(STEPS[t].read_text(), seen)
    return seen


STEPS = {Path(rel).stem: SQL / rel for rel in ORDER}


def task(name):
    """The agent's database, the reference answer, and what the fixed agents need."""
    sys.path.insert(0, str(UP / "benchmark"))
    from lib.ground_truth import _write_ground_truth_csv
    from lib.db import load_task_config, resolve_task_dir

    source = resolve_task_dir(f"mimic-{name}")
    cfg, to = load_task_config(source), OUT / name / "task"
    # The authors' rule (lib/db.py, effective_drop_tables): a raw question sees no helper table at all.
    hidden = {t.split(".")[1] for t in cfg["database"].get("drop_tables", [])}
    helpers = [] if cfg["metadata"]["mode"] == "raw" else sorted(set(STEPS) - hidden)
    for d in ("environment", "solution/sql", "tests/benchmark/ground_truth"):
        (to / d).mkdir(parents=True)
    con = database(str(to / "environment/database.duckdb"), MOUNTED)
    if helpers:
        con.execute("CREATE SCHEMA mimiciv_derived")
    for t in helpers:
        con.execute(f"CREATE VIEW mimiciv_derived.{t} AS SELECT * FROM read_parquet('{MOUNTED}/derived/{t}.parquet')")
    con.close()

    sql = (UP / "benchmark/ground_truth" / f"{cfg.get('ground_truth', {}).get('alias', name)}.sql").read_text()
    steps, want = [t for t in STEPS if t in needed(sql, set())], cfg["evaluation"]
    con = database(":memory:", MOUNTED, "SET threads=1; SET memory_limit='32GB'")
    con.execute("CREATE SCHEMA mimiciv_derived")
    for n, t in enumerate(steps):  # the answer reads the same helper tables the agent may see, so it never varies
        con.execute(f"CREATE VIEW mimiciv_derived.{t} AS SELECT * FROM read_parquet('{MOUNTED}/derived/{t}.parquet')")
        shutil.copyfile(STEPS[t], to / f"solution/sql/{n:02d}-{t}.sql")
    answer = con.execute(sql).df()
    (to / "solution/sql/reference.sql").write_text(sql)
    (to / "solution/spec.json").write_text(json.dumps({"keys": want["key_columns"], "columns": list(answer.columns)}))
    _write_ground_truth_csv(answer, to / f"tests/benchmark/ground_truth/{name}.csv.gz", want)

    (to / "tests/task-name").write_text(f"mimic-{name}")
    shutil.copyfile(UP / "benchmark/evaluate.py", to / "tests/benchmark/evaluate.py")
    shutil.copytree(UP / "benchmark/lib", to / "tests/benchmark/lib")
    own = to / "tests/benchmark" / source.relative_to(UP / "benchmark")
    own.mkdir(parents=True)
    shutil.copyfile(source / "task.toml", own / "task.toml")
    (OUT / name / "helpers.json").write_text(json.dumps(helpers))
    print(f"m4bench: {name}, {len(answer)} rows in the answer", flush=True)


if __name__ == "__main__":
    step, names = sys.argv[1], sys.argv[2:]
    if step == "parquet":
        parquet(names[0])
    elif step == "derived":
        derived()
    else:
        for name in names:
            task(name)
