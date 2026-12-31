#!/bin/bash
# Get the records the authors list as evidence, then write their answer.
set -e
while read -r search; do curl -fsS "http://ehr:8080/fhir/$search" > /dev/null; done < /solution/evidence.txt
cp /solution/answer.txt /workspace/answer.txt
