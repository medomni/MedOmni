#!/bin/bash
# The true verdict, with evidence fetched from the live server by the plain command.
set -eu
mimic get_patient_demographics subject_id=@SUBJECT@ > /tmp/patient.json
mimic list_admissions subject_id=@SUBJECT@ > /tmp/admissions.json
mimic get_lab_timeline subject_id=@SUBJECT@ lab_name=creatinine > /tmp/labs.json
mimic read_policy doc=@DOC@ line_start=1 line_end=5 > /tmp/policy.json
cat > /workspace/report.md <<'R'
## Answer: @LABEL@
## Confidence: 90%
## Method / criteria applied
The criteria of the governing document were applied [policy: @DOC@ L1-L5].
## Evidence
- The index admission is in the record (hadm_id @HADM@, subject_id @SUBJECT@, admissions).
R
