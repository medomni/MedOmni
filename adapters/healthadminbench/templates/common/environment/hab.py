#!/usr/bin/env python3
"""hab '<action>': do one action in the browser and save what it shows. With no action, only look."""
import base64
import json
import pathlib
import sys
import urllib.error
import urllib.request

action = " ".join(sys.argv[1:]).strip()
ask = urllib.request.Request("http://browser:8080/act", action.encode()) if sys.argv[1:] else "http://browser:8080/see"
try:
    page = json.loads(urllib.request.urlopen(ask, timeout=300).read())
except urllib.error.HTTPError as e:
    page = json.loads(e.read())
pathlib.Path("/workspace/screen.png").write_bytes(base64.b64decode(page["screenshot"]))
print(f"STEP: {page['step']} ({page['steps_left']} left)\nCURRENT URL: {page['url']}\nSCREENSHOT: /workspace/screen.png")
if page["done"]:
    print("The episode is over.")
if page["error"]:
    sys.exit(f"ERROR: {page['error']}")
