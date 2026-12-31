"""One episode with the authors' own tools, over HTTP: GET /start shows how it began, POST /turn uses one or more tools.

The tools are run by the authors' TaskWorker. After every turn the calls and the state of the viewer are written the way the authors
score them to /record, which only the tests see.
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from src.agents.base_agent import ToolCall
from src.controller.task_worker import TaskWorker
from src.scoring.trajectory_logger import TrajectoryLogger

import desk

RECORD, LAST = Path("/record"), {"submit_answer", "submit_longitudinal_complete", "submit_birads_report"}
SHOWN = ("sliceIndex", "totalImages", "windowWidth", "windowCenter", "zoom", "seriesInstanceUID", "displaySetInstanceUIDs")  # build_system_prompt

RECORD.mkdir(exist_ok=True)
given, task = desk.load()
client = desk.services(given)
desk.reset(client, task)
log = TrajectoryLogger(task.id)
worker = TaskWorker(task=task, agent=None, client=client, preprocessor_url=desk.IMAGES, logger=log)
turn, over, one = 0, False, threading.Lock()


def save():
    for name, what in (("trajectory.json", [r.to_dict() for r in log.records]), ("final_state.json", client.get_viewport_state())):
        (RECORD / "part").write_text(json.dumps(what))
        (RECORD / "part").replace(RECORD / name)


def show(result, name):
    """A picture as a file, the rest as text, as the authors give a model both."""
    for key in ("image_b64", "image"):
        if isinstance(result, dict) and key in result:
            return {"result": {k: v for k, v in result.items() if k != key}, "png": result[key], "file": name}
    return {"result": result}


state = client.get_viewport_state()
start = {"results": [{"Current viewer state": {k: state[k] for k in SHOWN if k in state}}], "note": f"You have {task.max_turns} turns."}
if task.task_type == "vision_probe":
    picture = worker._get_dicom_image({"study_uid": task.vision_probe_study_uid, "series_uid": task.vision_probe_series_uid,
                                       "slice_index": task.vision_probe_slice_index})
    start["results"].append({"png": picture["image_b64"], "file": "question.png"})
save()


def play(calls):
    """One turn of TaskWorker.run."""
    global turn, over
    turn += 1
    shown = []
    for n, c in enumerate(calls):
        call = ToolCall(c["name"], c["arguments"], f"call_{n}")
        result, ok, error = worker._dispatch_tool(call, turn)
        log.log(turn=turn, tool_name=call.name, arguments=call.arguments, result=result, success=ok, error=error)
        shown.append({"tool": call.name, **(show(result, f"turn{turn:02d}-{n}-{re.sub('[^a-z_]', '', call.name)}.png") if ok else {"error": error})})
        if not ok and not client.is_ready():
            (RECORD / "broken").write_text(f"turn {turn}: the viewer is gone")  # ours, not the agent's
    over = turn >= task.max_turns or any(c["name"] in LAST for c in calls)
    save()
    return {"results": shown, "note": "The episode is over." if over else f"{task.max_turns - turn} turns left."}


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
        self.reply(200, start if self.path == "/start" else {"ok": True})

    def do_POST(self):
        with one:
            if over:
                return self.reply(409, {"error": "The episode is over; no tool can be used any more."})
            try:
                calls = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                good = calls and all(isinstance(c["name"], str) and isinstance(c["arguments"], dict) for c in calls)
            except (ValueError, TypeError, KeyError):
                good = False
            if not good:
                return self.reply(400, {"error": "A turn is a tool's name and its arguments as a JSON object. Nothing was done, and no turn was used."})
            try:
                self.reply(200, play(calls))
            except Exception as e:
                (RECORD / "broken").write_text(f"turn {turn}: {type(e).__name__}")
                self.reply(500, {"error": "the viewer broke"})


ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
