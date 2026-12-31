# AgentRx

One ICU stay is one atom task: the agent reads the first 48 hours and gives one probability that the patient dies.
There is no score for a single patient; the benchmark's score is AUROC over the whole set.

- **The data here is invented.** The authors' own dataset creator drops every stay with no discharge note, and
  MIMIC-IV-Note 2.2 is not on this machine, so no real cohort can be formed. Every patient, note, event and label in
  this set is made up, and `adapter.toml` says so. No number from it means anything.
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
