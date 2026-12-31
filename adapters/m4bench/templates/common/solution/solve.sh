#!/bin/bash
# The authors' reference SQL, rerun from the mounted tables inside the agent's own container.
set -e
python /solution/solve.py > /logs/agent/solve.log 2>&1
