#!/bin/bash
# If the grader crashes, no reward is written: that is our failure, not the agent's.
cd /tests && python -B grade.py
