"""The checks of privacy: no licensed data leaves your machine. Five rules, and each is an exact fact.

    No data in the recipe     every file of a recipe is text, and none holds a patient's id of your copy
    Only named data           a task set names its data, and its builder is handed that data and no other
    "Public" needs proof      data is licensed, unless its policy says open or MedOmni fetched it itself
    The licence's places      a model reads licensed data only where the policy allows, and no name is a patient's id
    Closed network            with licensed data, a task reaches the allowed models and nothing else

The Core names these rules (core/promises.py). This file is how MedOmni looks today. Each check gives a list of
problems. An empty list is a pass, and anything else stops the build. There is no warning
and no exception: a rule states only what a script can decide exactly, and a rule that can't look stops.

Three ideas decide how a rule is written:

1. Look at what is there, not at what the benchmark says about itself. Whether data is licensed comes from the
   dataset's policy, and what a task can reach from its task.toml.
2. Forgetting is safe. A missing file, a missing line or an unknown address gives the strictest answer.
3. A message names a file or a task, and never repeats what was found there.

What these rules don't see: licensed data in other words (labels typed out, an id in another form, a record as a
sentence, packed text); what a builder does while it runs, as a normal program with your data in reach; a Dockerfile
that sends data while its image is built; and a policy.yaml that says "open" for licensed data.
"""
from __future__ import annotations

import ipaddress
import re
import tomllib
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from medomni.core.promises import CLOSED, NO_DATA, ONLY_NAMED, PLACES, PUBLIC
from medomni.core.protocol import Card, Data
from medomni.pipeline.checks.policy import DataPolicy, Permission, Place

RULES = (NO_DATA, ONLY_NAMED, PUBLIC, PLACES, CLOSED)
EVERYWHERE = "*"


# ---- No data in the recipe -----------------------------------------------------------------------------------------------


def no_data(recipe: Path, ids: Iterable[str] = (), in_data: Iterable[str] | None = None) -> list[str]:
    """The files of this recipe that are not text, or that hold a patient's id.

    A recipe is what a person can read, so a link, a compiled file and a binary file are refused whatever is in them.
    `ids` say what a patient's id looks like, one pattern per dataset, from each policy.yaml. `in_data` are the values
    of `id_like` that the Pipeline found in your copy: then a seed or the number of a paper, which only looks like an
    id, is no problem. Without `in_data` nobody has looked, and everything that looks like an id counts.
    """
    patterns, found = [re.compile(i) for i in ids], None if in_data is None else set(in_data)
    out = []
    for name, file in _files(recipe):
        text = _text(file)
        if text is None:
            why = "is a link" if file.is_symlink() else "is not text; a recipe holds only what a person can read"
        else:
            like = {m.group() for p in patterns for m in p.finditer(name + "\n" + text)}
            why = "holds a patient's id" if (like if found is None else like & found) else ""
        if why:
            out.append(f"{name} {why}")
    return out


def ids_named(dataset: str, policy: DataPolicy | None) -> list[str]:
    """A licensed dataset's policy says what a patient's id looks like. Without it nobody can look for one, so it stops."""
    return [] if policy is None or policy.ids else [f"{dataset}: its policy.yaml doesn't say what a patient's id looks like"]


def id_like(recipe: Path, ids: Iterable[str]) -> set[str]:
    """Everything in this recipe that looks like a patient's id, for the Pipeline to look up in your copy."""
    patterns = [re.compile(i) for i in ids]
    texts = (name + "\n" + (_text(file) or "") for name, file in _files(recipe))
    return {m.group() for text in texts for p in patterns for m in p.finditer(text)}


def _files(recipe: Path) -> list[tuple[str, Path]]:
    """Every file of a recipe by name. A folder that is a link is not entered: the link itself is the problem."""
    files = sorted(p for p in recipe.rglob("*") if p.is_symlink() or p.is_file())
    return [(f.relative_to(recipe).as_posix(), f) for f in files]


def _text(file: Path) -> str | None:
    """A file as text, or None if it isn't one: a link, a compiled file, or bytes that are not UTF-8 text."""
    if file.is_symlink() or file.suffix.lower() == ".pyc":
        return None
    content = file.read_bytes()
    try:
        return None if b"\0" in content else content.decode("utf-8")
    except UnicodeDecodeError:
        return None


# ---- Only named data -----------------------------------------------------------------------------------------------------


def named(card: Card, set_: str) -> list[Data]:
    """The datasets that one task set needs, as its card names them. The builder is handed these and no other."""
    return [d for d in card.data if not d.sets or set_ in d.sets]


def only_named(card: Card, set_: str) -> list[str]:
    """A task set names at least one dataset. Tasks come from data, so a set that names none either holds its data in
    the recipe or reads data that nobody was told about, and then no other rule here knows what to protect."""
    return [] if named(card, set_) else [f"the task set '{set_}' names no data, so nobody knows what it is built from"]


# ---- "Public" needs proof ------------------------------------------------------------------------------------------------


def licensed(policy: DataPolicy | None, fetched: bool = False) -> bool:
    """Is this data licensed? Only a fact can say no, and there are two such facts.

    The dataset's policy says "open". Or MedOmni itself fetched every file of your copy from the public addresses that
    the card lists, and checked each hash (`fetched`, which the Pipeline knows from its own receipt).

    The benchmark is not asked. One that may call its own data open decides its own safeguards. A hash alone proves
    nothing either: a card can list the hashes of licensed files. So data that you bring yourself, and that has no
    policy, is licensed.
    """
    return policy.access != "open" if policy is not None else not fetched


def public(dataset: str, policy: DataPolicy | None, fetched: bool = False) -> list[str]:
    """Licensed data without a policy builds nothing, because nobody has written down where its tasks may go."""
    said = (f"{dataset} counts as licensed, and has no policy.yaml that says where its tasks may go. Data is public only if its "
            "policy says so, or if MedOmni fetched it itself from the addresses that benchmark.toml lists under `downloads`")
    return [] if policy is not None or fetched else [said]


# ---- The licence's places ------------------------------------------------------------------------------------------------


def place(address: str | None) -> Place:
    """Where a model is, from the address that the run will call. Never from what somebody typed about it.

    No address means the model's own company, so it is cloud. So is a name we can't place. Only this machine and the
    private addresses of your own network are local.
    """
    host = urlsplit(address if "//" in (address or "") else f"//{address or ''}").hostname or ""
    if host in ("localhost", "host.docker.internal"):
        return "local"
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return "cloud"
    outside = ip.is_unspecified or ip.is_link_local  # link-local holds the address that cloud machines ask about themselves
    return "local" if ip.is_loopback or (ip.is_private and not outside) else "cloud"


def may_read(policy: DataPolicy | None, address: str | None) -> Permission:
    """May the model at this address read this data? It covers the agent's model and an LLM as judge alike.

    Without a policy nobody has written down what the licence allows, so the data stays on local models.
    """
    where = place(address)
    if policy is None:
        return "allow" if where == "local" else "deny"
    return policy.routes.local if where == "local" else policy.routes.cloud


def readers(dataset: str, policy: DataPolicy | None, addresses: Iterable[str]) -> list[str]:
    """The models at these addresses that may not read this licensed dataset."""
    return [f"{dataset} may not be read by a model at a {place(a)} address" for a in addresses if may_read(policy, a) == "deny"]


def conditions(dataset: str, policy: DataPolicy | None, addresses: Iterable[str]) -> list[str]:
    """What the licence asks of you before a model at one of these addresses reads the data, in the policy's own words.

    This is no problem and stops nothing, as in MedOmni 0.3: the licence allows the model under a condition that only
    you can meet, such as a contract with its company. The Pipeline prints it, and you answer for it.
    """
    said = {place(a) for a in addresses if may_read(policy, a) == "conditional"}
    words = policy.route_conditions if policy else {}
    return [f"{dataset}: a model at a {w} address may read it only under this condition: {words.get(w, 'see its policy.yaml')}"
            for w in sorted(said)]


def no_ids(names: Iterable[str], ids: Iterable[str], what: str) -> list[str]:
    """No name that leaves the machine is a patient's id. A task's name shows in logs and results, and a score is
    published. `what` says what is named: "tasks" or "parts of the score". The name itself is never repeated."""
    patterns = [re.compile(i) for i in ids]
    n = sum(any(p.search(name) for p in patterns) for name in names)
    return [f"names that look like a patient's id: {n} {what}"] if n else []


def no_task_parts(parts: Iterable[str], tasks: Iterable[str]) -> list[str]:
    """No part of a score is named by a task: a number for each task is a record of each patient."""
    tasks = list(tasks)
    n = sum(any(len(t) > 2 and t in part for t in tasks) for part in parts)
    return [f"{n} parts of the score are named by a task; a score holds numbers over many tasks"] if n else []


# ---- Closed network ------------------------------------------------------------------------------------------------------


def closed(task: Path, licensed: bool, models: Iterable[str] = (), compose: Mapping[str, Any] | None = None) -> list[str]:
    """With licensed data, the agent and the tests of this task reach only the allowed models.

    `models` are the hosts of the agent's model and the judge, which `readers` has already allowed. `compose` is what
    the task's docker-compose.yaml says, or None if it has none. A compose file must close the network by itself, in
    the strict form of MedOmni 0.3: then task.toml doesn't matter. One that doesn't is refused whatever task.toml
    says, because Docker follows the compose file. Without one, task.toml decides, read the way Harbor reads it.
    """
    if not licensed:
        return []
    if compose is not None:
        return [] if sealed(compose) else ["its docker-compose.yaml doesn't close the network by itself"]
    out, allowed = [], {_host(m) for m in models}
    for who, name in (("agent", "agent"), ("verifier", "tests")):
        try:
            extra = {_host(h) for h in reach(task, who)} - allowed
        except (OSError, ValueError, AttributeError):  # no task.toml, or not TOML in UTF-8, or not the tables Harbor reads
            return ["its task.toml can't be read, so nobody knows what the task can reach"]
        if extra:
            out.append(f"the {name} could reach {'the internet' if EVERYWHERE in extra else ', '.join(sorted(extra))}")
    return out


def sealed(compose: Mapping[str, Any]) -> bool:
    """Does Docker itself close the network? This is the rule of MedOmni 0.3, unchanged: the file makes one network, it
    is internal, and every container is on it and on no other. A task may mount its own data from the host, as the
    tasks of MedOmni-Bench do: that opens no network."""
    networks, services = compose.get("networks"), compose.get("services")
    if not isinstance(networks, Mapping) or not isinstance(services, Mapping) or len(networks) != 1 or not services:
        return False
    internal = all(isinstance(n, Mapping) and n.get("internal") is True for n in networks.values())
    return internal and all(isinstance(s, Mapping) and s.get("networks") == list(networks) for s in services.values())


def reach(task: Path, who: str) -> set[str]:
    """The hosts that the agent or the tests ("verifier") can reach, by Harbor's rules. EVERYWHERE is the internet.

    Harbor leaves the network open unless task.toml closes it. So a forgotten line counts as open here too.
    """
    card = tomllib.loads((task / "task.toml").read_text(encoding="utf-8"))
    own = card.get(who, {})
    rule = own if own.get("network_mode") else own.get("environment", card.get("environment", {}))
    if rule.get("network_mode") == "no-network":
        return set()
    if rule.get("network_mode") == "allowlist":
        return set(rule.get("allowed_hosts", ()))
    return {EVERYWHERE}


def _host(address: str) -> str:
    """A host without its port, so that judge.example.org:443 is judge.example.org."""
    name, _, port = address.rpartition(":")
    return name if name and port.isdigit() else address
