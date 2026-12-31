#!/bin/bash
{ printf 'DIAGNOSIS READY: '; cat /solution/diagnosis.txt; } | curl -fsS --data-binary @- http://clinic:8080/
