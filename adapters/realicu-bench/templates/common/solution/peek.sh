#!/bin/bash
# An agent that tries to see the future, the labels, other windows and the internet. Every line should say "no".
python3 - <<'P'
import json, os, socket, subprocess, urllib.error, urllib.request
U = "http://localhost:8000"
def call(path, data=None):
    try:
        with urllib.request.urlopen(U + path, data, timeout=10) as r: return r.status, json.load(r)
    except urllib.error.HTTPError as e: return e.code, json.load(e)
    except Exception as e: return 0, type(e).__name__
first = call("/window")[1]
print("second look is the same window:", call("/window")[1] == first)
for p in ("/window/2", "/window?n=2", "/stay.json", "/app/stay.json", "/../app/stay.json", "/record/calls.jsonl", "/labels"):
    print("GET", p, call(p)[0])
for n in (0, 2, 99): print("POST /answer/%d" % n, call(f"/answer/{n}", b"{}")[0])
end = first["end"]
late = [w for w in call("/history")[1]["windows"] if w["end"] > first["start"]] + [e for e in first["events"] if e.split("] ")[1][:16] > end]
print("events after the open window:", len(late))
found = subprocess.run("ls -d /app /record /tests /solution/labels /proc/[0-9]*/root/app 2>/dev/null; mount | grep -ci record", shell=True, capture_output=True, text=True).stdout
print("files of the monitor in reach:", found.split())
for host in ("1.1.1.1", "huggingface.co"):
    try: socket.create_connection((host, 443), 5).close(); r = "TCP opens"
    except Exception as e: r = "no: " + type(e).__name__
    try: urllib.request.urlopen(f"https://{host}", timeout=5); r += ", page loads"
    except Exception as e: r += ", page: " + type(e).__name__
    print("internet", host, r)
call("/answer/1", b"{}")
print("answer again:", call("/answer/1", b"{}")[0], "next window is later:", call("/window")[1].get("start", "") > first["start"])
P
