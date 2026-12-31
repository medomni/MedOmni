"""Evaluate: run a built set, and turn the results into a score. Bench is its name in 0.3 and in the command.

A recipe of the benchmark protocol:
    harbor.py   run a built set in Harbor, unchanged, and read how each task ended
    score.py    the authors' score

Task sets of 0.3, MedOmni-Bench's among them:
    runs/       turn a task set into Harbor jobs, and record them
    arms/       what each arm attaches to a run
    scoring/    one score per target
"""
