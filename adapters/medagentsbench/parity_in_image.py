"""The authors' own code, run in a container with no network: their zero-shot prompt on the Hugging Face copy of the
questions, and their notebook's scoring on every published answer. /authors is their repository; prints one JSON record."""
import ast
import contextlib
import io
import json
import os
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

REPO = Path("/authors")
os.chdir(REPO / "plots")  # the notebook's paths start here


def prompts():
    """What their zero_shot.py sends a model that takes one message: the first call is caught, and nothing is sent."""
    for name, gives in {"tqdm": ["tqdm"], "openai": ["AzureOpenAI", "OpenAI"], "anthropic": ["AnthropicBedrock"], "dotenv": ["load_dotenv"], "pydantic": ["BaseModel"]}.items():
        sys.modules[name] = ModuleType(name)
        for x in gives:
            setattr(sys.modules[name], x, type(x, (), {"__init__": lambda self, *a, **k: None}))
    code = {"__name__": "zero_shot"}
    exec((REPO / "baselines/MedPrompt/zero_shot.py").read_text(), code)
    sent = []

    def create(messages, **_):
        sent.append(messages)
        raise RuntimeError("caught")

    client, asked = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))), {}
    for source, rows in json.loads(Path("/in/questions.json").read_text()).items():
        for q in rows:
            code["zero_shot"](q, client, "o3-mini", retries=1)
            [message] = sent.pop()
            asked[f"{source}/{q['realidx']}"] = message["content"]
    return asked


def scores():
    """(run, source, model, method, whether the notebook takes the file, [question, answer, right or wrong]) of every file on the hard set."""
    cell = "".join(json.loads((REPO / "plots/table1_performance.ipynb").read_text())["cells"][0]["source"])
    tree = ast.parse(cell)
    tree.body = [x for x in tree.body if isinstance(x, ast.FunctionDef)]
    nb = {"json": json, "os": os}
    exec(compile(tree, "table1_performance.ipynb", "exec"), nb)
    ours = ast.parse(Path("/tests/authors.py").read_text()).body[-1]
    if ast.dump(ours) != ast.dump(next(x for x in tree.body if x.name == ours.name)):
        sys.exit("the scoring code in the tests is not the notebook's")
    for path in sorted(REPO.glob("output/run-*/*/*-test_hard-*.json")):
        run, source = path.parts[-3], path.parts[-2]
        model, method = path.stem.split(f"-{source}-test_hard-")
        gold, ids = {}, {}
        for q in nb["load_jsonl"](f"../data/{source}/test_hard.jsonl"):
            gold[nb["question_key"](q)] = q
            ids.setdefault(nb["question_key"](q), []).append(q["realidx"])
        try:
            data, whole = nb["load_json"](f"../output/{run}/{source}/{path.name}"), True
        except ValueError:  # not every question answered: the notebook leaves the file out, but its answers can be scored
            data = [dict(x, answer_idx=gold[nb["question_key"](x)]["answer_idx"]) for x in json.loads(path.read_text()) if nb["question_key"](x) in gold]
            whole = False
        data = nb["deduplicate_data"](data)
        for x in data:  # like the notebook, know a question by its text: some older files number them in another way
            same = ids[nb["question_key"](x)]  # 19 questions are in their dataset twice: by its number, or else in turn
            x["id"] = f"{source}/{x['realidx'] if x['realidx'] in same else same.pop(0) if len(same) > 1 else same[0]}"
        rows = [[x["id"], x["predicted_answer"], nb["calculate_accuracy"]([x])] for x in data if "predicted_answer" in x]
        yield [run, source, model, method, whole and len(rows) == len(data), rows]


def published():
    """Every number in the notebook's tables for the hard set: [table, source or average, model, method, text]."""
    cells = json.loads((REPO / "plots/table1_performance.ipynb").read_text())["cells"]
    names = {}
    for c in cells[1:4]:  # each cell's own lists say what its rows and columns are
        for x in ast.parse("".join(c["source"])).body:
            if isinstance(x, ast.Assign) and x.targets[0].id in ("tasks", "models", "methods"):
                names.setdefault(id(c), {})[x.targets[0].id] = ast.literal_eval(x.value)

    def table(c):
        text = "".join(t for o in c["outputs"] for t in o.get("text", []))
        rows = [x for x in text.splitlines() if x.rstrip().endswith("\\\\") and ("cellcolor[HTML]" in x or "N/A" in x) and "multicolumn" not in x]
        clean = lambda s: re.sub(r"\\cellcolor\[HTML\]\{\w+\}|\\textbf|\\underline|[{}$]", "", s).replace("\\pm", "±").strip()
        return [[" ".join(clean(x).split()) for x in r.rstrip().removesuffix("\\\\").split("&")] for r in rows]

    runs, first, models = cells[1:4]
    n = names[id(runs)]
    columns = [(t, m) for t in [*n["tasks"], "average"] for m in n["models"]]
    for method, row in zip(n["methods"], table(runs), strict=True):
        yield from (["3 runs", t, m, method, x] for (t, m), x in zip(columns, row[1:], strict=True))
    n = names[id(first)]
    for (t, m), row in zip([(t, m) for t in n["tasks"] for m in n["models"]], table(first), strict=True):
        yield from (["run 0", t, m, method, x] for method, x in zip(n["methods"], row[2:], strict=True))
    n = names[id(models)]
    for m, row in zip(n["models"], table(models)[-len(n["models"]):], strict=True):
        yield from (["run 0", t, m, "zero_shot", x] for t, x in zip(n["tasks"], row[1:], strict=True))


with contextlib.redirect_stdout(io.StringIO()):
    found = {"prompts": prompts(), "files": list(scores()), "published": list(published())}
print(json.dumps(found))
