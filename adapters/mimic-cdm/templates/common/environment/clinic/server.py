"""One patient's record over plain HTTP. Every request goes through the authors' own parser and tools, and is written to /record."""
import json, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path[:0] = ["/app/stubs", "/app/upstream"]
import pandas as pd
from langchain.agents.tools import InvalidTool
from langchain.schema import AgentFinish
from agents.DiagnosisWorkflowParser import DiagnosisWorkflowParser
from tools.Tools import DoPhysicalExamination, RunImaging, RunLaboratoryTests

LIMIT = 10  # the authors' max_iterations: a tenth request leaves no turn for a diagnosis
RECORD = "/record/calls.jsonl"
PATHS = {"/physical-examination": "Physical Examination", "/laboratory-tests": "Laboratory Tests", "/imaging": "Imaging"}


def load(folder="/app/data"):
    patient = json.load(open(f"{folder}/patient.json"))
    for k in ("Laboratory Tests", "Microbiology", "Reference Range Lower", "Reference Range Upper"):
        patient[k] = {int(i): v for i, v in patient[k].items()}
    return patient, pd.DataFrame(json.load(open(f"{folder}/lab_test_mapping.json")))


class Clinic:
    def __init__(self, patient, mapping, record=RECORD):
        self.parser = DiagnosisWorkflowParser(lab_test_mapping_df=mapping)
        tools = [DoPhysicalExamination(action_results=patient),
                 RunLaboratoryTests(action_results=patient, lab_test_mapping_df=mapping),
                 RunImaging(action_results=patient)]
        self.tools = {t.name: t for t in tools}
        self.n, self.lock, self.record = 0, threading.Lock(), record
        open(record, "w").write(json.dumps({"event": "open", "limit": LIMIT}) + "\n")

    def write(self, row):
        with open(self.record, "a") as f:
            f.write(json.dumps(row) + "\n")

    def ask(self, tool, text):
        with self.lock:
            if self.n >= LIMIT:
                self.write({"event": "refused", "tool": tool, "request": text})
                return 409, "The case is closed: the request limit was reached.\n"
            out = self.parser.parse(f"Action: {tool}\nAction Input: {text}")
            if isinstance(out, AgentFinish):  # the text says "diagnosis:", which ends the authors' loop
                self.write({"event": "refused", "tool": tool, "request": text})
                return 400, "This is a diagnosis, not a request. Write it to the answer file.\n"
            act = out[0]
            if act.tool in self.tools:
                seen = self.tools[act.tool].run(act.tool_input)
            else:  # the same reply as the authors' agent loop gives
                seen = InvalidTool().run({"requested_tool_name": act.tool, "available_tool_names": list(self.tools)})
            self.n += 1
            self.write({"event": "call", "n": self.n, "request": text, "tool": act.tool, "tool_input": act.tool_input,
                        "custom_parsings": act.custom_parsings, "log": act.log, "observation": seen})
            return 200, seen


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, text):
        b = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self.reply(*((200, "ok\n") if self.path == "/health" else (404, "POST to " + ", ".join(PATHS) + "\n")))

    def do_POST(self):
        tool = PATHS.get(self.path)
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace").strip()
        if not tool:
            return self.reply(404, "POST to " + ", ".join(PATHS) + "\n")
        if tool != "Physical Examination" and not raw:
            return self.reply(400, "Say what you want in the request body, as plain text.\n")
        try:
            self.reply(*self.server.clinic.ask(tool, "None" if tool == "Physical Examination" else raw))
        except Exception as e:  # our failure, never the agent's: the grader sees it and gives no score
            self.server.clinic.write({"event": "crash", "tool": tool, "request": raw, "error": repr(e)})
            self.reply(500, "The clinic failed.\n")


if __name__ == "__main__":
    s = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    s.clinic = Clinic(*load())
    s.serve_forever()
