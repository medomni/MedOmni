#!/bin/bash
# The authors' code can name the true value, so what it says goes to a file of the run, never to the terminal.
# If grade.py fails there is no reward: that is our failure, not the agent's.
python -B /tests/grade.py > /logs/verifier/grade.log 2>&1
