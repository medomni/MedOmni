#!/bin/bash
# grade.py crashes -> no reward file -> the run counts as our failure, never as 0.
mkdir -p /logs/verifier
python3 /tests/grade.py
