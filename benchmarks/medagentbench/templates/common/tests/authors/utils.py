"""Stands in for the authors' utils.py: answers the grader's own lookups from the responses saved at build time."""
import json
import pathlib

SAVED = json.loads((pathlib.Path(__file__).parent.parent / "lookups.json").read_text())


class Missing(Exception):
    pass


def send_get_request(url, params=None, headers=None):
    if url not in SAVED:
        raise Missing(url.split("?")[0])
    return {"status_code": 200, "data": json.dumps(SAVED[url])}


send_get_request.Missing = Missing
