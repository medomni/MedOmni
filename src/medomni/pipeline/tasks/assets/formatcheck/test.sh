#!/bin/bash
# FORMAT CHECK ONLY — never a score. Copied into each built atom's tests/; expected.json sits beside this file.
# Copies the submission into /logs/verifier/ so post-run scoring can read it.
D="$(cd "$(dirname "$0")" && pwd)"
mkdir -p /logs/verifier
cp /workspace/submission/predictions.csv /logs/verifier/submission.csv 2>/dev/null || true
python3 "$D/format_check.py" /workspace/submission/predictions.csv "$D/expected.json" \
  > /logs/verifier/format_check.json 2> /logs/verifier/format_check.err || echo '{"format_ok": 0}' > /logs/verifier/format_check.json
# The reward files hold numbers only: Harbor stops on anything else, which would turn a malformed answer into an
# error instead of a 0. The reason the check gives stays beside them, in format_check.json.
python3 - <<'PY'
import json
try:
    value = int(json.load(open("/logs/verifier/format_check.json")).get("format_ok", 0) == 1)
except Exception:  # noqa: BLE001 — an unreadable check is a failed check, never an error
    value = 0
open("/logs/verifier/reward.json", "w").write(json.dumps({"format_ok": value}))
open("/logs/verifier/reward.txt", "w").write(str(value))
PY
# choosing-behavior record (FIX-1): pull this atom's gateway usage into the trial dir; absent gateway = fine
# status is never ambiguous (fix roadmap D8): ok (from the sidecar) | unreachable | no-gateway (noenc arm)
python3 - <<'PY' || true
import json, os, urllib.request
out = "/logs/verifier/gateway_usage.json"
if not os.environ.get("PERCEPTION_URL"):
    open(out, "w").write(json.dumps({"status": "no-gateway", "calls": []}))
else:
    try:
        with urllib.request.urlopen(os.environ["PERCEPTION_URL"].rstrip("/") + "/usage", timeout=10) as r:
            open(out, "w").write(r.read().decode())
    except Exception as e:
        open(out, "w").write(json.dumps({"status": "unreachable", "calls": [], "error": str(e)[:200]}))
PY
