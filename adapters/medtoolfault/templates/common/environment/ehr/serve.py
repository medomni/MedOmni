"""The authors' episode behind one address. Each POST is one message of the agent, handled by their own code: it reads the
JSON object, runs it on their record server, injects the fault and keeps the trace. /record is for the grader only."""
import json, threading, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from medtoolbench.research.build import save_gzip
from medtoolbench.research.fhir import HapiProcess
from medtoolbench.research.run import Episode

TURNS = 12  # the authors' limit
OVER = "The task is over. No more objects are accepted."
case, record = Path("/case"), Path("/record")
record.mkdir(exist_ok=True)
lock, episode, turns = threading.Lock(), None, 0
no_tokens = {"input_tokens": 0, "output_tokens": 0, "batch_seconds_per_item": 0}


def save():
    save_gzip(record / "episode.json.gz", episode.result())


def start():
    global episode
    setting = json.loads((case / "setting.json").read_text())
    store = HapiProcess(case, "/var/log/hapi", heap="2g").start()
    ready = Episode(store, json.loads((case / "task.json").read_text()), setting["hazard"], setting["condition"], case)
    with lock:
        episode = ready
        save()


def act(text):
    global turns
    with lock:
        if episode.done or turns >= TURNS:
            return OVER
        turns += 1
        try:
            episode.advance({"text": text, **no_tokens})
            save()
        except Exception:  # the authors' code answers every mistake of the agent itself, so this is our failure
            (record / "server_down.txt").write_text(traceback.format_exc())
            raise
        return OVER if episode.done else episode.messages[-1]["content"]


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, text):
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json" if text.startswith("{") else "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200 if episode else 503, "ok" if episode else "starting")
        self.reply(405, "Send one JSON object as the body of a POST request to http://ehr:8080/")

    def do_POST(self):
        text = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        try:
            self.reply(200, act(text))
        except Exception:
            self.reply(500, "The record server failed.")


threading.Thread(target=start, daemon=True).start()
ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
