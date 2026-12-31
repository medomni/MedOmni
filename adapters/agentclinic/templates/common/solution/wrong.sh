#!/bin/bash
# The common cold is the diagnosis of no case.
for line in 'How long have you felt this way?' 'REQUEST TEST: Chest_X-Ray' 'DIAGNOSIS READY: Common cold'; do
  curl -fsS --data-binary "$line" http://clinic:8080/ || exit 1
done
