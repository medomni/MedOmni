"""A read-only FHIR R4 server over the shared records, in place of the authors' Google Cloud FHIR store.

It notes which resources each call returned in /record/calls.jsonl. The tests read that file; the agent cannot.
A search parameter it does not know is refused, never ignored, so a search never returns more than was asked for."""
import functools, json, os, re, sqlite3, threading, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlencode, urlsplit

TYPES = ("Patient", "Encounter", "Condition", "MedicationRequest", "Procedure", "Observation", "MedicationAdministration",
         "Location", "Specimen", "Medication")  # the types the authors' agents may call
OF_A_PATIENT = set(TYPES) - {"Location", "Medication"}
TOKENS = {"code": ("code", "medicationCodeableConcept"), "category": ("category",), "status": ("status",), "class": ("class",),
          "type": ("type",), "identifier": ("identifier",), "gender": ("gender",)}
REFERENCES = {"encounter": ("encounter", "context"), "medication": ("medicationReference",), "specimen": ("specimen",),
              "part-of": ("partOf",), "location": ("location",), "has-member": ("hasMember",), "derived-from": ("derivedFrom",)}
DATES = {n: ("effectiveDateTime", "effectivePeriod", "period", "performedDateTime", "performedPeriod", "authoredOn", "recordedDate")
         for n in ("date", "authoredon", "effective-time", "recorded-date")}
PREFIXES = ("eq", "ne", "gt", "ge", "lt", "le", "sa", "eb")
CONTROLS = ("_count", "_page", "_summary", "_sort", "_format", "_total")
os.makedirs("/record", exist_ok=True)
open("/record/calls.jsonl", "a").close()
lock, local = threading.Lock(), threading.local()


class Bad(Exception):
    pass


def db():
    if not hasattr(local, "db"):
        local.db = sqlite3.connect("file:/records/records.sqlite?mode=ro&immutable=1", uri=True)
    return local.db


def load(blob):
    return json.loads(zlib.decompress(blob))


def codes(v):
    """Every (system, code, words) in an element: a code, a Coding, a CodeableConcept, an Identifier, or a list of them."""
    if isinstance(v, list):
        for x in v:
            yield from codes(x)
    elif isinstance(v, str):
        yield "", v, v
    elif isinstance(v, dict):
        if "coding" in v:
            yield from codes(v["coding"])
        if "text" in v:
            yield "", "", v["text"]
        if "code" in v or "value" in v:
            yield v.get("system", ""), str(v.get("code", v.get("value"))), v.get("display", "")


def references(v):
    if isinstance(v, list):
        for x in v:
            yield from references(x)
    elif isinstance(v, dict):
        if isinstance(v.get("reference"), str):
            yield v["reference"].split("/")[-1]
        yield from references(v.get("location"))


def moment(text):
    """A date as (first, last) second of what it names, timezone-naive, as text that sorts."""
    m = re.fullmatch(r"(\d{4})(?:-(\d\d)(?:-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?)?)?)?(?:Z|[+ -]\d\d:\d\d)?", text)
    if not m:
        raise Bad(f"'{text}' is not a date")
    got = [g for g in m.groups() if g]
    return tuple(".".join(got + fill[len(got):]) for fill in (["0000", "01", "01", "00", "00", "00"], ["9999", "12", "31", "23", "59", "59"]))


def span(v):
    if isinstance(v, str):
        return moment(v)
    return moment(v["start"])[0] if v.get("start") else "0", moment(v["end"])[1] if v.get("end") else "9"


def in_time(have, value):
    op, text = (value[:2], value[2:]) if value[:2] in PREFIXES else ("eq", value)
    (a, b), (c, d) = have, moment(text)
    return {"eq": c <= a and b <= d, "ne": not (c <= a and b <= d), "gt": b > d, "ge": b >= c, "lt": a < c, "le": a <= d,
            "sa": a > d, "eb": b < c}[op]


def matches(r, name, value):
    base, _, modifier = name.partition(":")
    wanted = value.split(",")
    if base in TOKENS and modifier in ("", "text"):
        have = [c for e in TOKENS[base] for c in codes(r.get(e))]
        if modifier:
            return any(w.lower() in words.lower() for w in wanted for _, _, words in have)
        return any((w.split("|")[0] in ("", s) and w.split("|")[1] in ("", c)) if "|" in w else w == c for w in wanted for s, c, _ in have)
    if base in REFERENCES and not modifier:
        have = {i for e in REFERENCES[base] for i in references(r.get(e))}
        return any(w.split("/")[-1] in have for w in wanted)
    if base in DATES and not modifier:
        have = [span(r[e]) for e in DATES[base] if e in r]
        return any(in_time(h, w) for h in have for w in wanted)
    raise Bad(f"the search parameter '{name}' is not supported here; see /fhir/metadata")


def when(r):
    return next((span(r[e])[0] for e in DATES["date"] if e in r), "")


@functools.lru_cache(maxsize=32)
def search(kind, query):
    """The ids of every resource that fits, in order."""
    where, args, rest, sort = ["type = ?"], [kind], [], ""
    for name, value in query:
        if name in ("_id", "id"):
            ids = value.split(",")
            where.append(f"id IN ({','.join('?' * len(ids))})")
            args += ids
        elif name in ("patient", "subject", "patient:Patient", "subject:Patient"):
            if kind not in OF_A_PATIENT - {"Patient"}:
                raise Bad(f"{kind} has no search parameter '{name}'")
            ids = [v.split("/")[-1] for v in value.split(",")]
            where.append(f"patient IN ({','.join('?' * len(ids))})")
            args += ids
        elif name == "_sort":
            sort = value
            if value.lstrip("-") not in ("date", "_id"):
                raise Bad("_sort takes date, -date, _id or -_id")
        else:
            rest.append((name, value))
            matches({}, name, value)  # refuse an unknown parameter even when nothing is found
    rows = db().execute(f"SELECT id, {'body' if rest or 'date' in sort else 'NULL'} FROM records WHERE {' AND '.join(where)} ORDER BY id", args)
    found = []
    for i, body in rows:
        r = load(body) if body else {}
        if all(matches(r, n, v) for n, v in rest):
            found.append((when(r) if "date" in sort else "", i))
    if sort:
        found.sort(reverse=sort.startswith("-"))
    return [i for _, i in found]


def number(text, name):
    if not text.isdigit():
        raise Bad(f"{name} must be a whole number")
    return int(text)


def metadata():
    def params(kind):
        own = [("_id", "token")] + [(n, "reference") for n in ("patient", "subject") if kind in OF_A_PATIENT - {"Patient"}]
        return own + [(n, t) for group, t in ((TOKENS, "token"), (REFERENCES, "reference"), (DATES, "date")) for n in group]
    return {"resourceType": "CapabilityStatement", "status": "active", "kind": "instance", "fhirVersion": "4.0.1", "format": ["json"],
            "rest": [{"mode": "server", "resource": [{"type": t, "interaction": [{"code": "read"}, {"code": "search-type"}],
                                                       "searchParam": [{"name": n, "type": k} for n, k in params(t)]} for t in TYPES]}]}


def outcome(text):
    return {"resourceType": "OperationOutcome", "issue": [{"severity": "error", "code": "invalid", "diagnostics": text}]}


def answer(url, host):
    """(status, what to send, the type and ids of the resources in it)"""
    path = urlsplit(url)
    parts = [p for p in path.path.split("/") if p]
    if parts[:1] != ["fhir"] or len(parts) not in (2, 3):
        return 404, outcome("use /fhir/<type>?<search> or /fhir/<type>/<id>"), None, []
    if parts[1:] == ["metadata"]:
        return 200, metadata(), None, []
    kind = parts[1]
    if kind not in TYPES:
        return 404, outcome(f"no resource type '{kind}' here; there are {', '.join(TYPES)}"), None, []
    if len(parts) == 3:
        row = db().execute("SELECT body FROM records WHERE type = ? AND id = ?", (kind, parts[2])).fetchone()
        return (200, load(row[0]), kind, [parts[2]]) if row else (404, outcome(f"no {kind} has this id"), None, [])
    query = parse_qsl(path.query, keep_blank_values=True)
    control = {n: v for n, v in query if n in CONTROLS}
    ids = search(kind, tuple((n, v) for n, v in query if n not in CONTROLS or n == "_sort"))
    size, start = min(number(control.get("_count", "100"), "_count"), 1000), number(control.get("_page", "0"), "_page")
    bundle = {"resourceType": "Bundle", "type": "searchset", "total": len(ids), "link": [{"relation": "self", "url": f"http://{host}{url}"}]}
    if control.get("_summary") == "count" or not size:
        return 200, bundle, None, []
    if "_summary" in control and control["_summary"] != "false":
        raise Bad("_summary takes count")
    page = ids[start:start + size]
    if start + size < len(ids):
        more = urlencode([(n, v) for n, v in query if n != "_page"] + [("_page", start + size)])
        bundle["link"].append({"relation": "next", "url": f"http://{host}/fhir/{kind}?{more}"})
    bundle["entry"] = [{"fullUrl": f"http://{host}/fhir/{kind}/{i}", "search": {"mode": "match"}, "resource": load(
        db().execute("SELECT body FROM records WHERE type = ? AND id = ?", (kind, i)).fetchone()[0])} for i in page]
    return 200, bundle, kind, page


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, record):
        body = json.dumps(record).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/fhir+json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200 if db().execute("SELECT 1 FROM records LIMIT 1").fetchone() else 503, {})
        try:
            code, record, kind, ids = answer(self.path, self.headers.get("Host", "ehr:8080"))
        except Bad as e:
            code, record, kind, ids = 400, outcome(str(e)), None, []
        except Exception as e:  # ours, not the agent's: the tests give no reward
            code, record, kind, ids = 500, outcome(type(e).__name__), None, []
        with lock, open("/record/calls.jsonl", "a") as f:
            f.write(json.dumps({"url": self.path, "status": code, "type": kind, "ids": ids}) + "\n")
        self.reply(code, record)

    def refuse(self):
        self.reply(405, outcome("this server is read-only"))

    do_POST = do_PUT = do_DELETE = do_PATCH = refuse


ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
