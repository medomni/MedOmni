# RealICU-Bench

One ICU stay, asked one of the authors' two questions, is one atom task. Inside the task the agent answers the
stay's windows in order: it asks the monitor for the next window, answers it, and only then sees what happened.

- **The two questions are the two templates.** Patient status asks whether the patient is improving and what the
  acute problems are; recommended action asks what to do next. Each has its own instruction and its own scorers,
  and the stay is the case, so the same stay appears under both.
- **The windows are inside the task, not across tasks.** Protocol v1 has no order between atom tasks, and this
  benchmark needs one, so the order lives where it can: the monitor serves window `n + 1` only after window `n` has
  been answered.
- **The monitor holds the whole stay** and gives out one window at a time. The window the agent is answering is
  masked according to the question, by the authors' own rule.
- **The per-window rows reach the scorer through the run folder.** The grader writes them into `/logs/verifier`,
  which Harbor keeps, so nothing about a patient travels through `results.jsonl`.
- **The authors' own `evaluation` package sits beside `score.py`**, so the summary over every window of the set is
  theirs rather than a rewrite of it.
- **`made-up` is the authors' own five invented patients**, published so that the pipeline can be run without a
  PhysioNet licence. `full` needs MIMIC-IV-Ext-RealICU, which was still under review when this was written.
