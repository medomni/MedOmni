"""The authors' Task Avg: the mean normalised score over the tasks of the set, a failed task counting 0.

That rule is theirs, from evaluate_llm_agents.py and their leaderboard. Domain Avg weighs each domain the same; with
one domain in the set the two are equal. The held-out split is ours, so these numbers are not their leaderboard's.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

DOMAINS = ("chemical-biology", "network-biology", "sequence", "perturbation-dynamics", "phenotype-disease",
           "single-cell", "text-integrated", "structure", "imaging")

ap = argparse.ArgumentParser()
ap.add_argument("--run", type=Path)
ap.add_argument("--out", type=Path)
a = ap.parse_args()
rows = [json.loads(x) for x in (a.run / "results.jsonl").read_text().splitlines()]

by_domain = defaultdict(list)
for r in rows:
    domain = next((d for d in DOMAINS if r["case"].startswith(d)), "unknown")
    # a task that ran out of time, or whose answer the authors' grader refused, scores 0: the authors' own rule
    by_domain[domain].append(float((r["rewards"] or {}).get("reward", 0.0)))

means = {d: sum(v) / len(v) for d, v in sorted(by_domain.items())}
flat = [x for v in by_domain.values() for x in v]
a.out.write_text(json.dumps({
    "value": round(100 * sum(flat) / len(flat), 2),
    "parts": {"domain_avg": round(100 * sum(means.values()) / len(means), 2),
              **{f"domain_{d}": round(100 * m, 2) for d, m in means.items()},
              "tasks": len(flat), "of_the_authors_76": len(flat),
              "holdout_is_ours": 1.0}}))
