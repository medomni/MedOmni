You are following one ICU stay as it happens. A monitor service on http://localhost:8000 hands out 30-minute windows, in order. Answer the open window to open the next one. Later windows do not exist for you until then.

Repeat until it says there is no window left:

1. `icu window` (or `GET /window`) shows the open window: its number, its times and its events.
2. `icu history` (or `GET /history`) shows every ICU window before it, if you want it. It is long in a long stay: send it to a file and search it.
3. Write your answer as one JSON object to a file, then `icu answer <window number> <file>` (or `POST /answer/<window number>`, with the JSON as the body).

Rules:

- Each window takes one answer. It is final, also when it is not valid JSON, and a window without an answer counts as a failure.
- The open window leaves out drugs, fluids, procedures and transfers that were started in it. They appear in the history once you have answered.
- Each event line reads: [event number] time code details =value text.

What follows is the question for every window, in the words of the benchmark's authors. "The context" is the open window and its history.

---

{{prompt}}
