# RealICU-Bench

**Tested on dummy data only. Not yet run on real data.** The five patients of the `made-up` set were invented by the authors, so no number from it means anything.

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

## How it was tested

Its 10 tasks of the `made-up` set are the same, file for file, as the version of protocol 1, and they pass the eight
rules. The `full` set needs MIMIC-IV-Ext-RealICU, which is not on this machine. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.

One fault was found and fixed in the move: the authors' modules are named `config`, `dataset` and `utils`, and Python
keeps a module by its name alone, so a second build in the same program read the first copy's code. The builder now
drops anything of theirs left from another copy.
