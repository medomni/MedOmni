#!/bin/bash
# Bytes that are not text.
head -c 2000 /dev/zero | tr "\0" "\377" > /workspace/answer.txt
