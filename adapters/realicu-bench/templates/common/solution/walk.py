"""Walk the stay and give the prepared answers: answers.json holds one text per window."""
import json, sys, urllib.request

answers = json.load(open(sys.argv[1]))
while True:
    w = json.load(urllib.request.urlopen("http://localhost:8000/window"))
    if "done" in w:
        break
    urllib.request.urlopen(f"http://localhost:8000/answer/{w['window']}", answers[w["window"] - 1].encode()).read()
print("answered", len(answers))
