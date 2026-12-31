"""Loads the authors' agentclinic.py unchanged. Only its `openai` is ours: their calls go to the model at URL.

The clinic and the tests both use this file. Their prompts, retries, temperature and scoring rule stay their own.
"""
import json
import os
import sys
import types
import urllib.error
import urllib.request
import warnings

note = lambda **row: None  # the clinic sets this, to record which model answered and every call that failed


class Refused(BaseException):
    """The address, the key or the model's name is wrong. The authors' code retries any Exception for 10 minutes."""


class ChatCompletion:
    @staticmethod
    def create(model, messages, **settings):
        body = json.dumps({"model": os.environ["MODEL"], "messages": messages, **settings}).encode()
        ask = urllib.request.Request(os.environ["URL"].rstrip("/") + "/chat/completions", body,
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {os.environ['KEY']}"})
        try:
            with urllib.request.urlopen(ask, timeout=120) as r:
                reply = json.load(r)
        except Exception as e:
            code = getattr(e, "code", type(e).__name__)
            note(model_error=code)
            if code in (401, 403, 404):
                raise Refused(code)
            raise
        note(model=reply.get("model", ""))
        return reply


for name, has in {"openai": {"ChatCompletion": ChatCompletion}, "anthropic": {}, "replicate": {}, "transformers": {"pipeline": None}}.items():
    sys.modules[name] = types.ModuleType(name)
    vars(sys.modules[name]).update(has)
warnings.filterwarnings("ignore", category=SyntaxWarning)

import agentclinic  # noqa: E402, F401
