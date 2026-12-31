"""Hand out one ICU stay, one window at a time. A later window opens only when the current one has an answer.

GET  /window      the open window: number, start, end, its events; or {"done": true}
GET  /history     every ICU window that ended before the open one, with all recorded events
POST /answer/<n>  the answer to window n, as text. The first one counts and cannot be changed
"""
import json, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ASKED = json.load(open("/app/stay.json"))["asked"]
RECORD, LOCK = "/record/calls.jsonl", threading.Lock()
position = sum('"kind": "answer"' in line for line in open(RECORD))   # survives a restart


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def note(self, **row):
        with open(RECORD, "a") as f:
            f.write(json.dumps({"kind": row.pop("kind"), **row}, ensure_ascii=False) + "\n")

    def do_GET(self):
        with LOCK:
            done = position >= len(ASKED)
            if self.path == "/health":
                return self.reply(200, {"ok": True})
            if self.path not in ("/window", "/history"):
                self.note(kind="refused", path=self.path[:200])
                return self.reply(404, {"error": "use GET /window, GET /history or POST /answer/<window>"})
            self.note(kind=self.path[1:], window=position + 1)
            if done:
                return self.reply(200, {"done": True})
            if self.path == "/window":
                w = ASKED[position]
                return self.reply(200, {"window": position + 1, "start": w["start"], "end": w["end"], "events": w["events"]})
            self.reply(200, {"windows": [h for a in ASKED[:position + 1] for h in a["new_history"]]})

    def do_POST(self):
        global position
        text = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8", "replace")
        with LOCK:
            if position >= len(ASKED) or self.path != f"/answer/{position + 1}":
                self.note(kind="refused", path=self.path[:200])
                return self.reply(409, {"error": "that window is not open"})
            self.note(kind="answer", window=position + 1, text=text)
            position += 1
            self.reply(200, {"saved": position})

    def log_message(self, *args):
        pass


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
