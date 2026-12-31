"""The authors' accuracy, with both of their answer parsers. Their strict parser is the headline."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]


def rate(key, part):
    return round(100 * sum((r["rewards"] or {}).get(key, 0) for r in part) / len(part), 2) if part else 0.0


a.out.write_text(json.dumps({"value": rate("reward", rows), "parts": {
    "legacy_parser": rate("legacy", rows),
    "questions": len(rows),
    "of_the_authors_1253": len(rows)}}))
