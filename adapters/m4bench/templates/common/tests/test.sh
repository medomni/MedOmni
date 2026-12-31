#!/bin/bash
# The authors' grader can name true values, so its output goes to a file in the private run folder, never to stdout.
# If grade.py fails, no reward is written: that is our failure, not the agent's.
umask 077
if ! python /tests/grade.py "$(cat /tests/task-name)" /workspace/output.csv > /logs/verifier/grader.log 2>&1; then
  echo "grader failed, see grader.log"
  exit 1
fi
