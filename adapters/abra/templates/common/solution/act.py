"""act.py <file>: each line is one turn, as tool names and arguments."""
import json
import subprocess
import sys

for line in open(sys.argv[1]):
    subprocess.run(["abra", *(x if isinstance(x, str) else json.dumps(x) for x in json.loads(line))], check=True)
