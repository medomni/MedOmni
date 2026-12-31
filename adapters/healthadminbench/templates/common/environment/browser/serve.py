"""One episode in the authors' own browser harness, over HTTP: POST /act takes one action, GET /see looks without acting.

The portals keep their state in the browser, so a new container is a fresh start. After every action the final state is read the
way the authors read it and written to /record, which only the tests see.
"""
import base64
import io
import json
import subprocess
import sys
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from loguru import logger

logger.remove()
logger.add(sys.stderr, level="WARNING")
from harness.config import TaskV2, settings
from harness.environment import EpicEnvironment

PORTALS, RECORD = "http://localhost:3002", Path("/record")
RECORD.mkdir(exist_ok=True)


def note(**row):
    with open(RECORD / "steps.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")


subprocess.Popen(["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3002"], cwd="/portals")
for n in range(120):
    try:
        urllib.request.urlopen(PORTALS + "/emr/worklist", timeout=5).read()
        break
    except OSError:
        time.sleep(1)
else:
    sys.exit("the portals did not start")

task = TaskV2(**json.loads(Path("/task.json").read_text()))
# the authors' main setting: screenshots only, which doubles the number of steps
env = EpicEnvironment(task, env_base_url=PORTALS, headless=True, include_axtree=False, max_steps=settings.get_task_max_steps(task.id, "screenshot_only"))


def see(page, error=None):
    png = io.BytesIO()
    page["screenshot"].save(png, "PNG")
    return {"step": env.step_count, "steps_left": env.max_steps - env.step_count, "done": env.done, "url": page["url"],
            "error": error, "screenshot": base64.b64encode(png.getvalue()).decode()}


def save():
    (RECORD / "state.tmp").write_text(json.dumps(env.get_final_state()))
    (RECORD / "state.tmp").replace(RECORD / "final_state.json")


last = see(env.reset())
save()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(200, {"ok": True} if self.path == "/health" else last)

    def do_POST(self):
        global last
        action = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace").strip()
        if not action:
            return self.reply(400, {**last, "error": "no action given"})
        if env.done:
            return self.reply(409, {**last, "error": "The episode is over; no more actions are taken."})
        try:
            page, _, _, info = env.step(action)
            last = see(page, info["error"])
            save()
        except Exception as e:  # the browser itself broke: ours, not the agent's
            note(step=env.step_count, action=action, broken=type(e).__name__)
            return self.reply(500, {**last, "error": "the browser broke"})
        note(step=env.step_count, action=action, error=info["error"], url=page["url"])
        self.reply(200, last)


HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()  # one thread: the browser belongs to it
