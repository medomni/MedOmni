"""What was the last potassium value? The answer is in the table, and the agent must find it."""
import hashlib

from medomni.pipeline.construct.templates import Case, TemplateBuilder
from medomni.pipeline.data import events

POTASSIUM = "LAB//50971"


class LastPotassium(TemplateBuilder):
    name, version = "dummy-lookup", "1"

    def cases(self):
        import pandas

        table = events(self, "mimic-iv-hosp")
        table["at"] = pandas.to_datetime(table.time)
        found = {}
        for person, rows in table.groupby("subject_id"):
            stays = rows[rows.code == "MIMIC//ADMISSION"].sort_values("at")
            if stays.empty:
                continue
            first = stays.iloc[0]
            until = first["at"] + pandas.Timedelta(hours=24)
            labs = rows[rows.code.str.startswith("LAB//") & (rows.visit_id == first.visit_id)].sort_values(["at", "code"])
            tests = labs[(labs.code == POTASSIUM) & (labs["at"] <= until) & labs.numeric_value.notna()]
            last = tests[tests["at"] == tests["at"].max()]
            if len(last) == 1:  # two tests in the same minute have no single right answer
                found[person] = (until, last.iloc[0].numeric_value, labs)
        for n, person in enumerate(sorted(found, key=lambda p: hashlib.sha256(f"7|{p}".encode()).hexdigest())[:20], 1):
            until, value, labs = found[person]
            yield Case("lookup", f"p{n:03d}", {"time": f"{until:%Y-%m-%d %H:%M}"},
                       shown={"environment/data/labs.csv": labs[["time", "code", "numeric_value"]].to_csv(index=False)},
                       hidden={"tests/answer.txt": str(value), "solution/solve.sh": f"echo {value} > /workspace/answer.txt\n",
                               "solution/wrong.sh": f"echo {value + 50} > /workspace/answer.txt\n"})
