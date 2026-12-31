#!/bin/sh
# The local CI script: the data check and the release check on the checkout's committed tree, as the GitHub workflow
# runs them. Exit 0 when both pass.
set -eu
top=$(git rev-parse --show-toplevel)
cd "$top"
py=${MEDOMNI_PYTHON:-"$top/.venv/bin/python"}
[ -x "$py" ] || py=python3
"$py" release/datacheck.py tree HEAD
"$py" -c 'import sys; from medomni.pipeline.cli import main; sys.exit(main(["dev", "studio", "release-check", "--no-images"]))'
