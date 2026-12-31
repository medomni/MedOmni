#!/usr/bin/env python3
"""abra <tool> '<arguments as JSON>': use one tool of the viewer. Several pairs in one command are one turn. Alone: the state at the start."""
import base64
import json
import pathlib
import sys
import urllib.error
import urllib.request

said = sys.argv[1:]
if len(said) == 1:
    said.append("{}")
if len(said) % 2:
    sys.exit("give each tool its arguments: abra <tool> '<arguments as JSON>' [<tool> '<arguments as JSON>' ...]")
calls = []
for name, text in zip(said[::2], said[1::2]):
    try:
        calls.append({"name": name, "arguments": json.loads(text)})
    except ValueError as e:
        sys.exit(f"the arguments of {name} are not JSON: {e}. Nothing was done, and no turn was used")
ask = urllib.request.Request("http://desk:8080/turn", json.dumps(calls).encode()) if calls else "http://desk:8080/start"
try:
    reply = json.loads(urllib.request.urlopen(ask, timeout=900).read())
except urllib.error.HTTPError as e:
    sys.exit(json.loads(e.read())["error"])
for shown in reply["results"]:
    if "png" in shown:
        path = pathlib.Path("/workspace/images") / shown["file"]
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(base64.b64decode(shown.pop("png")))
        shown["image"] = str(path)
        del shown["file"]
    print(json.dumps(shown))
print(reply["note"])
