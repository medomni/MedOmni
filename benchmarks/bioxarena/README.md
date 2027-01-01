# BioXArena

76 biomedical machine-learning jobs. In each the agent trains a model on public training rows and predicts a held-out
split. One job is one atom task.

- **One template.** What differs between jobs is the data, the held-out answers and the authors' own `grade.py`, and
  each of those is a file of the case.
- **The held-out split is ours.** The real test labels are private and scored on CodaBench, so `builder.py` cuts 20% of
  the authors' public `train.csv` with seed 20261216. The score is not comparable with their leaderboard, and
  `score.py` reports `holdout_is_ours`.
- **3 of 76 tasks.** Only the chemical-biology domain's data is on this machine (23.7 MB of 48.9 GB), and those three
  run on a CPU. The other domains need up to 24.9 GB each.
- **Chance is not zero.** The authors normalise each task's measure so that 1.0 is their reference result. On the
  classification tasks, which are half of the set, that normalisation puts a random guess at about 0.5, because AUROC
  is 0.5 for a coin. A score near 0.5 here therefore means an agent that learned nothing, not one that did half the
  job. A `score.json` carries the authors' official measure and nothing added, so this belongs here and not there.

## How it was tested

Its 3 tasks are the same, file for file, as the version of protocol 1, and they pass the eight rules. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.
