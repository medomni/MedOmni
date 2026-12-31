#!/bin/bash
# act.sh <file>: do the file's actions, one a line
while IFS= read -r action; do
    hab "$action" < /dev/null || exit 1
done < "$1"
