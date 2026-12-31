"""The authors' side of HealthAdminBench for MedOmni's parity rules: the prompts their own code writes, and their frozen answer key."""
import hashlib
import json
import re
import subprocess
import tarfile

from medomni.pipeline.evaluate.protocol.parity_rules import NotPossible, ParityRules

ROOT = "health-admin-bench-795605f2678bfdf496a5279ade46eaf8d7f43a16/"
START = "You are an autonomous web agent"
REPLY_FORMAT = re.compile(r"ACTION FORMAT:\n.*?\n\n(?=Examples:)", re.S)

# runs inside Docker, with the authors' code: each task's first prompt in their main setting (general hints, screenshots only)
ASK = """
import json, sys
from harness.prompts import ActionSpace, PromptBuilder, PromptMode
said = {}
for name, t in json.load(sys.stdin).items():
    b = PromptBuilder(mode=PromptMode.GENERAL, action_space=ActionSpace.COORDINATE)
    b.set_task_context(portal=t["metadata"].get("payer_portal"), task_category=t["challengeType"], env_base_url="http://localhost:3002")
    user = b.build_user_prompt(goal=t["goal"], url="", step=1, axtree_txt="")
    said[name] = b.build_system_prompt() + "\\n\\n" + user[:user.index("\\n\\nCURRENT URL")]
print(json.dumps(said))
"""
CLOSED = ("the authors' published runs are in a Hugging Face dataset that needs an account; what is open counts passed checks for an older version of "
          "the tasks, without the answers")


class HealthAdminBench(ParityRules):
    authors = "the authors' own prompt builder, and the hashes of their frozen task set v3.0"

    def __init__(self, *args):
        super().__init__(*args)
        with tarfile.open(self.data / "healthadminbench/repo.tar.gz") as repo:
            self.frozen = json.load(repo.extractfile(ROOT + "leaderboard/task_sets/v3.0.json"))["tasks"]
            self.theirs = {c.case: json.load(repo.extractfile(ROOT + self.frozen[c.case]["path"])) for c in self.cases}

    def authors_questions(self):
        browser = next(iter(self.tasks.values())) / "environment/browser"
        image = subprocess.run(["docker", "build", "-q", str(browser)], check=True, capture_output=True, text=True).stdout.strip()
        said = json.loads(subprocess.run(["docker", "run", "--rm", "-i", "--network", "none", image, "python3", "-c", ASK], check=True, capture_output=True,
                                         text=True, input=json.dumps(self.theirs)).stdout)
        return {c.task: said[c.case] for c in self.cases}

    def explain(self, task, ours, theirs):
        cut, n = REPLY_FORMAT.subn("", theirs)
        if n == 1 and START in ours and cut.strip() == ours[ours.index(START):].strip():
            return "ours opens with how to use the browser from a shell, and leaves out their reply format (THINKING, ACTION, KEY_INFO); the rest is the same"
        return ""

    def authors_key(self):
        return {c.task: self.frozen[c.case]["sha256"] for c in self.cases}

    def our_key(self, task):
        return hashlib.sha256((self.tasks[task] / "tests/task.json").read_bytes()).hexdigest()

    def authors_answers(self):
        raise NotPossible(CLOSED)

    def authors_benchmark_scores(self):
        raise NotPossible(CLOSED)


if __name__ == "__main__":
    HealthAdminBench.main()
