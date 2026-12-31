"""The record server's front door. GET goes to the authors' FHIR server; POST is recorded and acknowledged, never applied,
as in the authors' own runner. Every call is written to /record/calls.jsonl, which only the grader reads."""
import json, os, subprocess, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = os.environ.get("EHR_UPSTREAM", "")
ACK = "POST request accepted and executed successfully. Please call FINISH if you have got answers for all the questions and finished all the requested tasks"
os.makedirs("/record", exist_ok=True)
open("/record/calls.jsonl", "a").close()
lock = threading.Lock()
if not UPSTREAM:
    UPSTREAM = "http://127.0.0.1:8081"
    subprocess.Popen(["java", "--class-path", "/app/main.war", "-Dloader.path=main.war!/WEB-INF/classes/,main.war!/WEB-INF/,/app/extra-classes",
                      "org.springframework.boot.loader.PropertiesLauncher", "--server.port=8081"], cwd="/app",
                     env={**os.environ, "JAVA_TOOL_OPTIONS": "-Xms512m -Xmx1536m -Djava.security.egd=file:/dev/./urandom"},
                     stdout=open("/var/log/fhir.log", "w"), stderr=subprocess.STDOUT)


def note(**row):
    with lock, open("/record/calls.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            try:
                urllib.request.urlopen(UPSTREAM + "/fhir/metadata", timeout=5).read(1)
                return self.reply(200, "ok", "text/plain")
            except Exception as e:
                return self.reply(503, str(e), "text/plain")
        url = self.path + ("" if "_format=" in self.path else ("&" if "?" in self.path else "?") + "_format=json")
        try:
            with urllib.request.urlopen(UPSTREAM + url, timeout=120) as r:
                code, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, body = e.code, e.read()
        except Exception as e:
            note(method="GET", url=self.path, status="server_down")
            return self.reply(502, json.dumps({"error": str(e)}))
        note(method="GET", url=self.path, status=code)
        self.reply(code, body)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        try:
            payload = json.loads(raw)
        except ValueError:
            note(method="POST", url=self.path, status="invalid", raw=raw[:2000])
            return self.reply(400, "Invalid POST request", "text/plain")
        note(method="POST", url=self.path, status="accepted", payload=payload)
        self.reply(200, ACK, "text/plain")


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
