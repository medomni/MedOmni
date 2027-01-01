# CliniCARE-Bench

**Tested on dummy data only. Not yet run on real data.** The four patients this repository can build are invented, so no number from the `made-up` set means anything.

One of the authors' 25 scenarios, asked of one patient, is one atom task. The agent reads that patient's record
through the authors' own `mimic_tools` service and writes a report whose `## Answer:` line is one of four verdicts.

- **A scenario is a template.** Each of the 25 is a different question with its own rubrics and its own label rules,
  so each is a way of asking, and the patient it is asked about is the case.
- **Cases are numbered, and their id is kept beside them.** The authors' task id ends in a hash of the patient and
  the scenario parameters, with no salt, which can be turned back by trying every patient id, so it is treated as a
  patient id and is not a case id here. Cases are numbered in the order of the cohort file, and
  `score/upstream-ids.json` maps each one to their id, so a run can still be put beside theirs. That file stays on
  this machine. Their id does reach the agent inside their own prompt, which is their text and is not changed here.
- **The verdict needs no model.** Their verifier reads it with a regular expression and compares it to the expected
  one. Two judged numbers exist and neither is computed here: the policy relevance rubric, which their own
  `policy_scoring.py` would judge from inside the grader when `JUDGE_API_KEY` is set, and the process rubrics, which
  they judge after a run. With no key the deterministic policy checks still run, which is what happens here.
- **The verdict travels as a number**, because a reward is a number and macro-F1 needs the class, not the score.
- **The service holds one patient.** `mimic-tools` is given only that patient's rows, with the dictionary tables
  whole, so an agent cannot read anyone else even if it asks.
- **`made-up` invents four patients**, two scenarios, one of each of the four verdicts. Nobody in it is real.

## The data

`full` needs three PhysioNet datasets converted to Parquet by the authors' own `build_local.py`, their `full750.csv`
cohort from MedHELM, and the 67 guideline files their `acquire_corpus.py` fetches. None of those are on this machine,
which is why `made-up` exists.

## How it was tested

Its 4 tasks of the `made-up` set are the same, file for file, as the version of protocol 1, and they pass the eight
rules. The `full` set needs MIMIC-IV, MIMIC-IV-Note and MIMIC-IV-ED through the authors' own build step, which has not
been run on this machine. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.
