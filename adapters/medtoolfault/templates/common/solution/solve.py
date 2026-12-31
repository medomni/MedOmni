import json, pathlib, urllib.request

from medtoolbench.research.oracle import solve


def send(action):
    with urllib.request.urlopen(urllib.request.Request("http://ehr:8080/", json.dumps(action).encode()), timeout=300) as r:
        return r.read()


def call(method, path, body=None, actor="agent"):
    return json.loads(send({"method": method, "path": path, **({} if body is None else {"body": body})}))


send({"final": solve(json.loads(pathlib.Path("/solution/question.json").read_text()), call)})
