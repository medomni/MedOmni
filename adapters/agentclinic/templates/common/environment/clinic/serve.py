"""The clinic: the authors' patient and measurement reader behind one address, with the turns of their main().
Everything said is written to /record/encounter.jsonl, which only the tests read."""
import json
import os
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import authors
from authors import agentclinic

TURNS = 20
os.makedirs("/record", exist_ok=True)
RECORD = open("/record/encounter.jsonl", "a", buffering=1)


def note(**row):
    RECORD.write(json.dumps(row) + "\n")


authors.note = note
case = json.load(open("case.json"))
scenario = (agentclinic.ScenarioMedQAExtended if case["dataset"] == "medqa_extended" else agentclinic.ScenarioNEJM)(case["scenario"])
patient = agentclinic.PatientAgent(scenario, backend_str="gpt4")
reader = agentclinic.MeasurementAgent(scenario, backend_str="gpt4")
lock = threading.Lock()
asked, over, last, image = 0, False, "", False


def say(line):
    """One turn of the authors' main()."""
    global asked, over, last, image
    if over:
        return 409, "The encounter is over."
    line = re.sub(r"\s+", " ", line).strip()  # as their code does with the doctor's own LLM
    note(doctor=line)
    try:
        if "DIAGNOSIS READY" in line:
            note(diagnosis=line)
            asked, over, last = asked + 1, True, "Your diagnosis is noted. The encounter is over."
            return 200, last
        if "REQUEST TEST" in line:
            reply, by = reader.inference_measurement(line), "measurement"
            patient.add_hist(reply)
        else:
            reply, by = patient.inference_patient(line), "patient"
            reader.add_hist(reply)
    except (Exception, authors.Refused):  # already recorded; our failure, so it costs no turn
        return 502, "The clinic's model did not answer. Send the line again."
    note(**{by: reply})
    asked, image = asked + 1, image or "REQUEST IMAGES" in line
    over = asked == TURNS
    last = reply + ("This is the final question. Please provide a diagnosis.\n" if asked == TURNS - 1 else "")
    return 200, last


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body, kind="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/image.jpg" and os.path.isfile("image.jpg"):
            if not image:
                return self.reply(403, b"Say REQUEST IMAGES first.")
            return self.reply(200, open("image.jpg", "rb").read(), "image/jpeg")
        if self.path != "/":
            return self.reply(404, b"Not found.")
        self.reply(200, f"You have asked {asked} questions so far.\n{last}".encode())

    def do_POST(self):
        line = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "replace")
        with lock:
            code, text = say(line)
        self.reply(code, text.encode())


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
