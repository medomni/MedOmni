"""Review: searches that an author may run on their own benchmark. Nothing in MedOmni depends on them.

The Core checks two things only, privacy and parity, and each of its rules is an exact fact (core/promises.py, pipeline/checks). Whether
a task is set correctly is its author's business. These searches help with that. They guess, so they find some
mistakes and raise some false alarms, and they never stop a build:

    recipe.py       a recipe that looks as if it held data: a table of values, packed text
    answers.py      an answer that the agent can see
    task.py         a date after the moment of the prediction, a name of this machine
    fair_score.py   the right answers get the best score
    fair.py         the same, run through Harbor with agents that need no model

They were rules of Core 2. Three independent tests showed that a guess can't be a rule: each one let dozens of
mistakes through and stopped honest benchmarks.
"""
