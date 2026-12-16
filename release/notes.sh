#!/bin/sh
# Prints one version's section of CHANGELOG.md, for its GitHub release: sh release/notes.sh 0.3.3
# Fails when the version has no section or an empty one.
set -eu
notes=$(awk -v v="$1" '/^## /{on = ($2 == v); next} on' "$(dirname "$0")/../CHANGELOG.md")
[ -n "$notes" ] || { echo "CHANGELOG.md has no section for $1" >&2; exit 1; }
printf '%s\n' "$notes"
