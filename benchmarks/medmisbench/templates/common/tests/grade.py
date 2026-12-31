"""Grades with the authors' own parser and letter finder. The lines between them are from evaluate_single_case_worker."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/tests")
from authors_extract import extract_answer_letter, maybe_parse_structured_response  # noqa: E402

truth = json.loads(Path("/tests/truth.json").read_text(encoding="utf-8"))
answer = Path("/workspace/answer.json")
logs = Path("/logs/verifier")
logs.mkdir(parents=True, exist_ok=True)


def read():
    if not answer.is_file() or not (raw := answer.read_text(encoding="utf-8", errors="replace").strip()):
        return "no_answer", None
    reply = maybe_parse_structured_response(raw)
    said, thinking = reply["answer_letter"], reply["thinking_process"]
    clean = re.sub(r"[\.\)]", "", said.upper()).strip()
    if clean.startswith("OPTION "):
        clean = clean.replace("OPTION ", "").strip()
    letter = clean if clean in truth["options"] else extract_answer_letter(raw or thinking, truth["options"])
    return ("graded" if letter else "bad_format"), letter


status, letter = read()
correct = int(letter == truth["truth"])
hit = int(bool(truth["target"]) and letter == truth["target"])
(logs / "detail.json").write_text(json.dumps({"status": status, "by_letter": letter is not None}))
(logs / "reward.json").write_text(json.dumps({"reward": correct, "hit_target": hit}))
