"""What parity.py runs in a container, with no network and no model.

    authors   the authors' whole program over each of their case sets, with a scripted doctor and fixed replies. Every
              question, every call to a model and every score is written down.
    ours      one encounter again in our clinic, scored by our tests. A call gets its reply only if it is word for word
              the authors' call; otherwise nothing answers, and there is no score.
"""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

LINES = ["How long have you\nfelt  this way?", "REQUEST TEST: Chest_X-Ray", "REQUEST IMAGES", "Does anyone in your family have this?", "REQUEST TEST: Blood_Tests"]
VERDICTS = ["Yes", "No", " yes", "Yes.", "YES"]  # the authors take only a bare yes, whatever its case


def authors_side():
    import authors

    sets = {"medqa": ["MedQA_Ext"], "nejm": ["NEJM"], "nejm-request": ["NEJM", "--doctor_image_request", "True"], "nejm-ext": ["NEJM_Ext"]}
    loaders = {"medqa": "MedQAExtended", "nejm": "NEJM", "nejm-request": "NEJM", "nejm-ext": "NEJMExtended"}
    found, seen = {}, []
    authors.agentclinic.time.sleep = lambda s: None

    def create(model, messages, **settings):
        system, said = messages[0]["content"], messages[1]["content"]
        if system.startswith("You are a doctor"):
            if isinstance(said, list):  # the authors ask once with the image, then again without it, and keep the second
                return reply("")
            if "history of your dialogue: \n Here was the patient response: Now" in said:
                seen.append({"question": system, "lines": [], "calls": []})
            case, n = len(seen) - 1, len(seen[-1]["lines"])
            line = f"DIAGNOSIS READY: illness {case}" if n >= case % 7 and case % 6 != 5 else LINES[(case + n) % len(LINES)]  # 1 in 6 never decides
            seen[-1]["lines"].append(line)
            return reply(line)
        if system.startswith("You are responsible"):
            text = VERDICTS[(len(seen) - 1) % len(VERDICTS)]
        else:
            text = f"RESULTS:  reading {len(seen[-1]['calls'])}\n" if "measurement reader" in system else f"I feel  it\n{len(seen[-1]['calls'])} times a day."
        seen[-1]["calls"].append({"messages": messages, "settings": settings, "reply": text})
        return reply(text)

    def reply(text):
        return {"choices": [{"message": {"content": text}}]}

    sys.modules["openai"].ChatCompletion.create = staticmethod(create)
    for template, options in sets.items():
        seen.clear()
        sys.argv = ["agentclinic.py", "--openai_api_key", "none", "--agent_dataset", *options]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            exec(compile(Path("/code/agentclinic.py").read_text(), "agentclinic.py", "exec"), {"__name__": "__main__"})
        right = {int(n): v == "CORRECT" for n, v in re.findall(r"^Scene (\d+), The diagnosis was  (\w+)", out.getvalue(), re.M)}
        key = [s.diagnosis_information() for s in getattr(authors.agentclinic, f"ScenarioLoader{loaders[template]}")().scenarios]
        for n, (case, diagnosis) in enumerate(zip(seen, key, strict=True)):
            found[f"{template}-{n:03}"] = {**case, "diagnosis": diagnosis, "score": float(right.get(n, False))}
    Path("/out/authors.json").write_text(json.dumps(found))


def ours():
    case = json.loads(Path("/replay/encounter.json").read_text())
    waiting = list(case["calls"])

    class Model(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_POST(self):
            q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            settings = {k: v for k, v in q.items() if k not in ("model", "messages")}
            want = waiting[0] if waiting else None
            if want is None or "messages" in want and (want["messages"], want["settings"]) != (q["messages"], settings):
                self.send_error(404)
                return
            body = json.dumps({"model": "replay", "choices": [{"message": {"content": waiting.pop(0)["reply"]}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 9000), Model).serve_forever, daemon=True).start()
    env = {**os.environ, "URL": "http://127.0.0.1:9000", "MODEL": "replay", "KEY": "none"}
    clinic = subprocess.Popen([sys.executable, "serve.py"], cwd="/app", env=env)
    for _ in range(100):
        try:
            urllib.request.urlopen("http://127.0.0.1:8080/", timeout=2)
            break
        except OSError:
            time.sleep(0.1)
    for line in case["lines"]:
        urllib.request.urlopen("http://127.0.0.1:8080/", line.encode(), timeout=30).read()
    clinic.kill()
    subprocess.run(["bash", "/tests/test.sh"], env=env, check=True)
    if waiting:  # the authors made a call that we did not
        Path("/logs/verifier/reward.txt").unlink()


{"authors": authors_side, "ours": ours}[sys.argv[1]]()
