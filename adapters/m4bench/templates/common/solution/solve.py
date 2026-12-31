import json, shutil
from pathlib import Path

import duckdb

here = Path("/solution")
shutil.copyfile("/workspace/database.duckdb", "/tmp/work.duckdb")
con = duckdb.connect("/tmp/work.duckdb")
con.execute("SET threads=4; SET memory_limit='12GB'; SET temp_directory='/tmp/duck'; DROP SCHEMA IF EXISTS mimiciv_derived CASCADE; CREATE SCHEMA mimiciv_derived")
for f in sorted((here / "sql").glob("[0-9]*.sql")):
    con.execute(f.read_text())
con.execute((here / "sql/reference.sql").read_text()).df().to_csv("/workspace/output.csv", index=False)
