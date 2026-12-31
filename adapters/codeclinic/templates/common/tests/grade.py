"""Score one reply with the authors' own function, unchanged. Only the model is replaced: the agent has already replied."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "authors"))
import pandas as pd
import qa_eval


class NoSession:
    """The authors open the database for each question. The agent has had its own, so nothing is opened here."""

    def get_query_stats(self):
        return {"query_count": 0, "query_time_total_sec": 0.0}

    def close(self):
        pass


def right(row, reply):
    """Whether the authors count this reply as right. No reply is None, which they score as 0."""
    def replied(items, *_, **__):
        for item in items:
            item["verdict"] = None if reply is None else qa_eval._parse_qa_verdict(reply, answer_type=item["answer_type"])

    qa_eval._create_code_session = lambda **_: NoSession()
    qa_eval._run_react_loops_api = replied
    done = qa_eval.evaluate_qa_performance(func=None, func_code="", dataset_df=pd.read_csv(row), concept_name="", db_path="", provider="anthropic", max_patients=1)
    assert done["total"] == 1
    return done["correct"]


if __name__ == "__main__":
    answer = Path("/workspace/answer.txt")
    reward = right(HERE / "row.csv", answer.read_text(errors="replace") if answer.is_file() else None)
    Path("/logs/verifier/reward.txt").write_text(str(reward))
