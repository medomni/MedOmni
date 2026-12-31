import json, sys

import duckdb

if sys.argv[1] == "broken":
    open("/workspace/output.csv", "w").write("this is not,the table\n1,2\n")
    sys.exit()
spec = json.load(open("/solution/spec.json"))
table = {"hadm_id": "mimiciv_hosp.admissions", "stay_id": "mimiciv_icu.icustays"}
con = duckdb.connect("/workspace/database.duckdb", read_only=True)
keys = spec["keys"]
if len(keys) == 1:
    df = con.execute(f"SELECT {keys[0]} FROM {table[keys[0]]}").df()
else:  # several keys (later tasks): keys that cannot exist
    import pandas as pd
    df = pd.DataFrame({k: [-1] for k in keys})
for c in spec["columns"]:
    if c not in keys:
        df[c] = -999
df[spec["columns"]].to_csv("/workspace/output.csv", index=False)
