"""Rebuild the conversation from the server's own record and hand it to the authors' grader, unchanged."""
import json, pathlib, sys
from types import SimpleNamespace as N

sys.path.insert(0, "/tests")
from authors import refsol

refsol.print = lambda *a, **k: None  # it prints the true values; logs must not hold them

BASE = "http://ehr:8080/fhir/"
ACK = "POST request accepted and executed successfully"
out = pathlib.Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
case = json.loads(pathlib.Path("/tests/case.json").read_text())
record = pathlib.Path("/record/calls.jsonl")
if not record.is_file():
    sys.exit("the record server left no record: our failure, no reward")
calls = [json.loads(x) for x in record.read_text().splitlines()]
if any(c["status"] == "server_down" for c in calls):
    sys.exit("the record server was down during the run: our failure, no reward")
history = []
for c in calls:
    url = BASE + c["url"].removeprefix("/fhir/")
    if c["method"] == "GET":
        history += [N(role="agent", content=f"GET {url}"), N(role="user", content="Here is the response from the GET request")]
    elif c["status"] == "accepted":
        history += [N(role="agent", content=f"POST {url}\n{json.dumps(c['payload'])}"), N(role="user", content=ACK)]
    else:
        history += [N(role="agent", content=f"POST {url}\n{c['raw']}"), N(role="user", content="Invalid POST request")]
answer = pathlib.Path("/workspace/answer.json")
if not answer.is_file():
    reward, status = 0, "no_answer"
else:
    text = answer.read_text(errors="replace").strip()
    try:
        status = "graded" if isinstance(json.loads(text), list) else "bad_format"
    except ValueError:
        status = "bad_format"
    try:
        reward = int(getattr(refsol, case["id"].split("_")[0])(case, N(result=text, history=history), BASE) is True)
    except refsol.send_get_request.Missing as e:
        sys.exit(f"the grader asked for something the build did not save: {e}")
    except Exception as e:  # the authors' eval.py also turns a grader error into a wrong answer
        reward, status = 0, "graded"
        print("grader error:", type(e).__name__)
(out / "detail.json").write_text(json.dumps({"status": status, "gets": sum(c["method"] == "GET" for c in calls), "posts": sum(c["method"] == "POST" for c in calls)}))
(out / "reward.txt").write_text(str(reward))
