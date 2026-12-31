#!/bin/bash
curl -fsS http://ehr:8080/ -d '{"final": {"mrn": "wrong", "age": -5, "value": -12345, "date": "1900-01-01", "completed": false}}' > /dev/null
