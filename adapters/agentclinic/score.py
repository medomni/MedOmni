"""The authors' score: the share of cases with the right diagnosis. They score each of their case sets on its own, and
the paper's main score is the one on AgentClinic-MedQA, the first 107 MedQA cases."""
import argparse
import json
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]


def accuracy(rows):  # no diagnosis, or none in time, is a wrong one
    return round(100 * sum(r["status"] == "graded" and r["rewards"]["reward"] for r in rows) / len(rows), 2)


parts = {name: [r for r in rows if r["template"] == template] for name, template in
         {"medqa_extended": "medqa", "nejm": "nejm", "nejm_image_on_request": "nejm-request", "nejm_extended": "nejm-ext"}.items()}
a.out.write_text(json.dumps({"value": accuracy([r for r in rows if r["template"] == "medqa" and int(r["case"]) < 107]),
                             "parts": {name: accuracy(rows) for name, rows in parts.items() if rows} if parts["nejm"] else {}}))
