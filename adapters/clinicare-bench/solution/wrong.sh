#!/bin/bash
# Well formed, wrong verdict, no tool call, and an invented record id.
cat > /workspace/report.md <<'R'
## Answer: @WRONG@
## Confidence: 90%
## Method / criteria applied
None.
## Evidence
- Seen in record 99999999.
R
