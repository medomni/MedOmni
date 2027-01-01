"""LLM as judge, the way Harbor does it: a task's own tests call the model, with the key Harbor gives them.

MedOmni calls no model and never reads the key. It checks where the judge is before a run starts, since the judge reads
what the agent wrote, and it names the judge in the score.
"""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import tomllib
from urllib.parse import urlsplit

from medomni.pipeline.evaluate.protocol.spec import Built, BuiltFolder, Judge, Judged

from . import ProtocolError

_VARIABLE = re.compile(r"\$\{([^}:]+)(?::-(.*))?\}")  # Harbor's own way to write one


def _value(text: str) -> str:
    """`${NAME:-default}` as Harbor would read it here."""
    m = _VARIABLE.fullmatch(text)
    if m is None:
        return text
    if m[1] not in os.environ and m[2] is None:
        raise ProtocolError(f"the judge needs a setting: export {m[1]}")
    return os.environ.get(m[1], m[2])


def host(judge: Judge) -> str:
    """The one address the tests may reach."""
    url = urlsplit(_value(judge.url))
    if not url.hostname:
        raise ProtocolError("the judge's address is not a URL")
    return url.hostname


def _is_here(name: str) -> bool:
    """Whether it is this machine's own address. A name is not: only an address can be checked."""
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        ip = None
    if name == "localhost" or ip and (ip.is_loopback or ip.is_unspecified):
        raise ProtocolError(f"the tests run in a container, where {name} is the container itself; give this machine's own address")
    if ip is None:
        return False
    with socket.socket(socket.AF_INET6 if ip.version == 6 else socket.AF_INET) as s:
        try:
            s.bind((name, 0))
        except OSError:
            return False
    return True


def judged(card: Built, task_set: BuiltFolder) -> Judged | None:
    """The judge a run would use now, once its tests can reach it and have every variable they need."""
    if card.judge is None:
        return None
    address = host(card.judge)
    if address != card.judge_host:
        raise ProtocolError(f"{card.benchmark}/{card.set} was built for another judge address; build it again")
    route = "local" if _is_here(address) else "cloud"
    if route == "cloud" and urlsplit(_value(card.judge.url)).scheme != "https":
        raise ProtocolError("a judge that is not on this machine needs an https address")
    for task in sorted([*task_set.tasks.glob("*/task.toml"), *task_set.tasks.glob("*/*/task.toml")]):  # with arms, one folder deeper
        for value in tomllib.loads(task.read_text(encoding="utf-8")).get("verifier", {}).get("env", {}).values():
            _value(value)
    default = _VARIABLE.fullmatch(card.judge.model)
    return Judged(model=_value(card.judge.model), authors_model=default[2] or "" if default else card.judge.model, route=route)
