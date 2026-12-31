"""Fair score: the right answers get the best score, and giving up never pays.

A scorer is the authors' own code, and a small slip in it changes every result: a sign the wrong way round, or tasks
that the agent didn't finish left out of the average. Nobody sees that in a table of results. So before a benchmark is
accepted, its scorer scores five agents that have no model, and whose rank is known beforehand:

    right   every answer is the right one
    wrong   every answer is a wrong one
    broken  every answer is in a wrong form, such as words where a number is asked
    half    the right answer on every second task, and out of time on the others
    none    out of time on every task

MedOmni 0.3 does the same for its own benchmark with stand-in agents. Here the rule fits any scorer. The Pipeline runs
the agents; this file only says what their scores must look like.
"""
from __future__ import annotations

from collections.abc import Mapping

from medomni.core.protocol import Score

AGENTS = ("right", "wrong", "broken", "half", "none")
#: Who must score better than whom, whether the same score is enough, and what it means if not.
RULES = (("right", "wrong", False, "wrong answers score as well as the right ones"),
         ("right", "half", False, "an agent that gives up on half of the tasks scores as well as one that answers all"),
         ("right", "none", False, "an agent that answers nothing scores as well as one that is right"),
         ("right", "broken", False, "answers in a wrong form score as well as the right ones"),
         ("half", "none", True, "an agent that answers nothing scores better than one that is right on half of the tasks"))


def problems(scores: Mapping[str, Score], better: str = "higher") -> list[str]:
    """What is unfair about these five scores. An empty list is a pass.

    Some authors give no overall number, only parts, such as an AUROC and a Brier score. Nobody says which way each
    part goes, so there the rule is weaker: the two agents of a rule must differ in some part.
    """
    missing = [a for a in AGENTS if a not in scores]
    if missing:
        return [f"no score for the agent '{a}'" for a in missing]
    if scores["right"].value is None and not scores["right"].parts:
        return ["the right answers get no score"]
    # No rule puts "broken" below "wrong": a ranking may count a malformed answer as "don't know", which beats a wrong one.
    out = [f"the agent '{a}' gets no score at all; only an agent that answers nothing may"
           for a in ("wrong", "broken", "half") if scores[a].value is None and not scores[a].parts]
    for first, second, same, why in RULES:
        a, b = scores[first], scores[second]
        if a.value is None or b.value is None:  # no number to compare: with parts on both sides, they must differ
            unfair = not same and bool(a.parts) and a.parts == b.parts
        else:
            ahead = b.value > a.value if better == "higher" else b.value < a.value
            unfair = ahead or (b.value == a.value and not same)
        if unfair:
            out.append(why)
    return out
