"""The authors' tool server, unchanged, plus a record of every call that the agent cannot touch."""
import json
import os

from mimic_tools import api, serve
from starlette.responses import Response

RECORD = os.environ.get("MIMIC_RECORD", "/record/calls.jsonl")
open(RECORD, "a").close()
count = 0


@api.app.middleware("http")
async def record(request, call_next):
    global count
    if request.url.path != "/call-tool":
        return await call_next(request)
    sent = await request.body()
    reply = await call_next(request)
    body = b"".join([part async for part in reply.body_iterator])
    count += 1
    line = {"n": count, "status": reply.status_code, "request": sent.decode("utf-8", "replace"), "reply": body.decode("utf-8", "replace")}
    with open(RECORD, "a") as f:
        f.write(json.dumps(line) + "\n")
    return Response(body, reply.status_code, media_type="application/json")


if __name__ == "__main__":
    serve.main()
