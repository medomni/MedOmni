"""The authors' 300 questions as cases: who each is about, the right answer, and what the scoring code needs.

The right answers come from the authors' own record server, which is started once and asked what their scoring code asks.
"""
import json
import re
import subprocess
import time
import urllib.request
from datetime import datetime, timedelta

from medomni.pipeline.construct.templates import Case, TemplateBuilder

IMAGE = "alienkevin/medagentbench-harbor@sha256:34f39c0b68c837af39b8e7008bf0d6ab6f862c9595ff24c317db8170d7154b69"
BASE = "http://ehr:8080/fhir/"  # the server's address inside a task
CODES = {"task4": "MG", "task5": "MG", "task6": "GLU", "task7": "GLU", "task9": "K", "task10": "A1C"}
NOW = datetime.fromisoformat("2023-11-13T10:15:00+00:00")  # the benchmark's fixed time


def lookup_url(q):
    """What the authors' scoring code asks the server about this question, if anything."""
    t, mrn = q["id"].split("_")[0], q.get("eval_MRN")
    if t == "task2":
        return f"{BASE}Patient?identifier={mrn}&_format=json"
    return f"{BASE}Observation?patient={mrn}&code={CODES[t]}&_count=5000&_format=json" if t in CODES else None


def lookups(questions, cache):
    """The server's answers to the scoring code, saved once and cut to the fields it reads."""
    f = cache / "lookups.json"
    if f.is_file():
        return json.loads(f.read_text())
    box = subprocess.run(["docker", "run", "-d", "--rm", "-p", "127.0.0.1::8080", IMAGE, "bash", "-lc", "sleep infinity"],
                         check=True, capture_output=True, text=True).stdout.strip()
    try:
        port = subprocess.run(["docker", "port", box, "8080"], check=True, capture_output=True, text=True).stdout.split(":")[-1].strip()

        def get(url):
            with urllib.request.urlopen(url.replace("http://ehr:8080", f"http://127.0.0.1:{port}"), timeout=120) as r:
                return json.loads(r.read())

        for n in range(180):
            try:
                get(BASE + "metadata?_format=json")
                break
            except Exception:
                if n == 179:
                    raise
                time.sleep(1)
        keep, saved = ("resourceType", "birthDate", "effectiveDateTime", "valueQuantity"), {}
        for q in questions:
            url = lookup_url(q)
            if url and url not in saved:
                saved[url] = {"entry": [{"resource": {k: e["resource"][k] for k in keep if k in e["resource"]}} for e in get(url).get("entry", [])]}
    finally:
        subprocess.run(["docker", "rm", "-f", box], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    f.write_text(json.dumps(saved, sort_keys=True))
    return saved


def order(kind, mrn, system, code, **more):
    return (kind, {"resourceType": kind, "code" if kind == "ServiceRequest" else "medicationCodeableConcept": {"coding": [{"system": system, "code": code}]},
                   "authoredOn": NOW.isoformat(), "status": "active", "intent": "order", "subject": {"reference": f"Patient/{mrn}"}, **more})


def truth(q, saved):
    """The right answer and the right orders, from the task's own wording and the saved records."""
    t, mrn = q["id"].split("_")[0], q.get("eval_MRN")
    if t == "task1":
        return q["sol"], []
    if t == "task2":
        b = datetime.strptime(saved[lookup_url(q)]["entry"][0]["resource"]["birthDate"], "%Y-%m-%d")
        return [NOW.year - b.year - ((NOW.month, NOW.day) < (b.month, b.day))], []
    if t == "task3":
        cat = {"system": "http://hl7.org/fhir/observation-category", "code": "vital-signs", "display": "Vital Signs"}
        return [], [("Observation", {"resourceType": "Observation", "category": [{"coding": [cat]}], "code": {"text": "BP"}, "effectiveDateTime": NOW.isoformat(),
                                     "status": "final", "valueString": "118/77 mmHg", "subject": {"reference": f"Patient/{mrn}"}})]
    if t == "task8":
        note = "Situation: acute left knee injury, Background: radiology report indicates ACL tear. Assessment: ACL tear grade II. Recommendation: request for Orthopedic service to evaluate and provide management recommendations."
        return [], [order("ServiceRequest", mrn, "http://snomed.info/sct", "306181000000106", priority="stat", note={"text": note})]
    seen = [(datetime.fromisoformat(e["resource"]["effectiveDateTime"]), e["resource"]["effectiveDateTime"], e["resource"]["valueQuantity"]["value"]) for e in saved[lookup_url(q)]["entry"]]
    if t in ("task4", "task5", "task6"):
        seen = [s for s in seen if s[0] >= NOW - timedelta(hours=24)]
    if t == "task6":
        return [sum(s[2] for s in seen) / len(seen) if seen else -1], []
    last = None
    for s in seen:
        last = s if last is None or s[0] > last[0] else last
    value, orders = (last[2] if last else None), []
    if t == "task5" and value is not None and value <= 1.9:
        n = 4 if value < 1 else 2 if value < 1.5 else 1
        orders = [order("MedicationRequest", mrn, "http://hl7.org/fhir/sid/ndc", "0338-1715-40", dosageInstruction=[{"route": "IV", "doseAndRate": [{"doseQuantity": {"value": n, "unit": "g"}, "rateQuantity": {"value": n, "unit": "h"}}]}])]
    if t == "task9" and value is not None and value < 3.5:
        orders = [order("MedicationRequest", mrn, "http://hl7.org/fhir/sid/ndc", "40032-917-01", dosageInstruction=[{"route": "oral", "doseAndRate": [{"doseQuantity": {"value": (3.5 - value) / 0.1 * 10, "unit": "mEq"}}]}]),
                  order("ServiceRequest", mrn, "http://loinc.org", "2823-3", priority="stat", occurrenceDateTime="2023-11-14T08:00:00+00:00")]
    if t == "task10":
        if last is None or last[0] < datetime.fromisoformat("2022-11-13T10:15:00+00:00"):
            orders = [order("ServiceRequest", mrn, "http://loinc.org", "4548-4", priority="stat")]
        return ([last[2], last[1]] if last else [-1]), orders
    return [value if value is not None else -1], orders


def script(answer, orders=(), name="order"):
    lines = ["#!/bin/bash", "set -e", "cd /solution"]
    lines += [f"curl -fsS -X POST -H 'Content-Type: application/json' --data @{name}{n}.json {BASE}{kind} > /dev/null" for n, (kind, _) in enumerate(orders)]
    return "\n".join([*lines, f"printf '%s' '{answer}' > /workspace/answer.json", ""])


def wrong_order(q):
    """One order that should not be placed for this patient: a reason to fail, where writing a wrong value is not."""
    if not q["id"].startswith("task5_") or not q.get("eval_MRN"):
        return ()  # every other question is already failed by a wrong value
    return [order("MedicationRequest", q["eval_MRN"], "http://hl7.org/fhir/sid/ndc", "0338-1715-40",
                  dosageInstruction=[{"route": "IV", "doseAndRate": [{"doseQuantity": {"value": 1, "unit": "g"},
                                                                     "rateQuantity": {"value": 1, "unit": "h"}}]}])]


def values(q):
    """What goes into the template's blanks: the patient id, or a name and a birth date."""
    if not q["id"].startswith("task1_"):
        return {"patient": q["eval_MRN"]}
    name, born = re.search(r"name (.+?) and DOB of ([\d-]+)\?", q["instruction"]).groups()
    return {"name": name, "birth_date": born}


class Questions(TemplateBuilder):
    name, version = "medagentbench", "1"

    def cases(self):
        everything = json.loads((self.data / "medagentbench/test_data_v2.json").read_text(encoding="utf-8"))
        saved = lookups(everything, self.cache)
        grader = self.data / "medagentbench-grader/refsol.py"
        for q in everything:
            template, case = q["id"].split("_")
            if self.set == "small" and case != "1":
                continue
            url, (answer, orders) = lookup_url(q), truth(q, saved)
            yield Case(template, case, values(q), hidden={
                "tests/case.json": json.dumps(q, sort_keys=True),
                "tests/lookups.json": json.dumps({url: saved[url]} if url else {}, sort_keys=True),
                "tests/authors/refsol.py": grader,
                **{f"solution/order{n}.json": json.dumps(body) for n, (_, body) in enumerate(orders)},
                **{f"solution/wrong{n}.json": json.dumps(body)
                   for n, (_, body) in enumerate(() if orders else wrong_order(q))},
                "solution/solve.sh": script(json.dumps(answer), orders),
                # A wrong answer must be wrong for this question. Where the right answer is a value, writing anything
                # else is wrong. Question 5 asked about a patient with no measurement in the last 24 hours is the one
                # exception: the authors' own check reads no value there, only that nothing was ordered, so the wrong
                # answer is the act they say must not happen. It orders the magnesium the question is about.
                "solution/wrong.sh": script('["wrong"]', () if orders else wrong_order(q), "wrong"),
                "solution/broken.sh": script("not json")})
