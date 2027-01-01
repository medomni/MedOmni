# AgentRx

**Tested on dummy data only. Not yet run on real data.** Every patient in the set this repository can build is invented, so no number from it means anything.

One ICU stay is one atom task: the agent reads the first 48 hours and gives one probability that the patient dies.
There is no score for a single patient; the benchmark's score is AUROC over the whole set.

- **The data here is invented.** The authors' own dataset creator drops every stay with no discharge note, and
  MIMIC-IV-Note 2.2 is not on this machine, so no real cohort can be formed. Every patient, note, event and label in
  this set is made up, and `benchmark.toml` says so. No number from it means anything.
- **The stays live in your copy, not here.** Write them once with
  `python datasets/agentrx-made-up/make.py <folder>`, and give that folder as the dataset `agentrx-made-up`. One seed
  draws them, so the files are the same every time. The recipe may hold no patients, invented ones included, so the
  builder only reads them.
- **The answer file is ours.** The authors' model never writes an answer: their code takes the next-token scores of
  "Yes" and "No" from one forward pass and softmaxes over the two. An agent cannot do that, so the agent writes a
  probability to a file.
- **Their prompt and their label disagree.** The prompt asks whether the patient dies in the ICU; the label,
  `in_hospital_mortality_48hr`, records death anywhere in hospital. The label here follows their label.
- **The probability reaches the score as a reward, and the truth does not.** `score.py` is handed the run folder and
  nothing else, so the grader puts the probability into `reward.json`. The labels are written once into the set's
  `score/` folder, which sits beside `score.py` and which no task mounts.
- **An AUROC can have no value.** It needs a patient who died and one who did not among the answers. With one missing
  the score says so instead of reporting 0, which would read as the agent scoring nothing.
- **Three of the authors' files are missing from their repository**, so their pipeline cannot start at all:
  `datasets/data_utils.py`, `rulebook_learning*.py` and `create_split.py`.

## How it was tested

Its 200 tasks are the same, file for file, as the version of protocol 1: 2,400 files, none different. It passes the
eight rules since 31 December 2026, when the invented stays moved out of the builder into `datasets/agentrx-made-up`.
Before that the rules stopped it, because a recipe that still gives tasks without data holds the data itself.
On 1 January 2027 the four fixed agents ran on all 200 in Docker: the right answers reach an AUROC of 1 and the wrong
ones 0. No answer and a malformed one get no score. No agent with a model has been run on it.
