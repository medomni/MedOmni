#!/bin/bash
# If grade.py fails, no reward is written: that is our failure, not the agent's.
cd /tmp && python3 -B /tests/grade.py
