"""Runs the authors' deterministic grader on the report and on the tool server's own record of calls."""
import json
import subprocess
import sys
from pathlib import Path

T, OUT, TMP = Path("/tests"), Path("/logs/verifier"), Path("/tmp/grade")
REPORT, RECORD = Path("/workspace/report.md"), Path("/record/calls.jsonl")


def trajectory(record):
    """The record in the shape the authors' evidence.py reads, with the text as their MCP proxy would give it."""
    steps = []
    for line in record.read_text().splitlines():
        c = json.loads(line)
        try:
            asked = json.loads(c["request"])
            tool, params = asked.get("tool"), asked.get("params") or {}
        except (ValueError, AttributeError):
            tool, params = None, {}
        reply = json.loads(c["reply"])
        if c["status"] != 200:
            text = f"ERROR: {c['status']}: {reply.get('detail')}"
        elif not reply.get("ok"):
            text = f"ERROR: {reply.get('error') or 'tool call failed'}"
        else:
            r = reply.get("result")
            text = json.dumps(r if isinstance(r, dict) else {"items": r})
        steps.append({"step_id": c["n"], "tool_calls": [{"tool_call_id": str(c["n"]), "function_name": tool, "arguments": params}],
                      "observation": {"results": [{"source_call_id": str(c["n"]), "content": text}]}})
    return {"steps": steps}


LABELS = ["YES", "NO", "INDETERMINATE_LACK_OF_DATA", "INDETERMINATE_MEDICAL_AMBIGUITY"]


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    corpus = TMP / "policy_corpus"
    corpus.mkdir(exist_ok=True)
    for name, text in json.loads((T / "policy_corpus.json").read_text()).items():
        (corpus / name).write_text(text)
    (TMP / "trajectory.json").write_text(json.dumps(trajectory(RECORD)))
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "POLICY_CORPUS_DIR": str(corpus)}
    subprocess.run([sys.executable, T / "evidence.py", "--trajectory", TMP / "trajectory.json", "--output", TMP / "evidence.jsonl"], check=True, env=env)
    subprocess.run([sys.executable, T / "judge.py", "--report-file", REPORT, "--rubrics-file", T / "rubrics.json",
                    "--trajectory-file", TMP / "trajectory.json", "--evidence-file", TMP / "evidence.jsonl", "--output", TMP / "reward.json"], check=True, env=env)
    got, detail = json.loads((TMP / "reward.json").read_text()), json.loads((TMP / "grades_detail.json").read_text())
    if got.get("rubrics_load_failed") or got.get("policy_judge_failed") or "grounding_error" in detail:
        sys.exit("the authors' grader failed: " + json.dumps(got))  # they would write 0.0 here
    # The verdict reaches score.py as a number, because a reward is a number and macro-F1 needs the class.
    # Their own grader is deterministic and makes no model call: the model judges only the process rubrics,
    # which are scored after a run and are not part of this measure.
    rewards = {"reward": float(got["score"]), "verdict": LABELS.index(detail.get("agent_label") or "")
               if (detail.get("agent_label") or "") in LABELS else -1,
               "report_present": int(bool(got["report_present"])),
               "label_parsed": int(bool(got["outcome_label_parsed"]))}
    for k in ("evidence_calls", "grounding_id_precision", "policy_f1"):
        if isinstance(got.get(k), (int, float)):
            rewards[k] = got[k]
    (OUT / "reward.json").write_text(json.dumps(rewards))


main()
