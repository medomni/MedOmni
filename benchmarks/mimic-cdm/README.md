# MIMIC-CDM

**Tested on dummy data only. Not yet run on real data.** The four patients this repository can build are invented, so no number from the `made-up` set means anything.

One hospital stay is one atom task. The agent is given the history of the present illness and must ask a clinic for
everything else — the physical examination, laboratory tests, imaging — at most nine times, then name one diagnosis
and its treatment. The authors' own parser and tools answer those requests, so a request is understood exactly as
their agent loop would understand it, and their evaluators grade the answer.

- **The clinic is a service of the task, not of the set.** It holds one patient's record and dies with the task.
  Sharing it would put 2,400 records in one place, and one agent could ask about another's patient.
- **The authors' code is downloaded, not copied.** It is MIT, and it runs inside the clinic and the grader rather
  than being read here, so `benchmark.toml` fetches it at one commit and checks every file against its hash.
- **A case's number says nothing.** Patients are ordered by a hash of the stay, so `cdm-0007` tells a reader
  nothing about the disease or where the patient sits in the dataset.
- **The disease reaches the scorer through `score/`.** The authors average per disease and then over the four
  diseases, so the scorer must know which is which. `builder.py` writes `diseases.json` beside `score.py`, which no
  task mounts, rather than passing it through the run.
- **Every number the score is made of travels as a named reward.** The authors' per-patient measures — the
  diagnosis, the tests asked for, the unnecessary ones, the treatment — are numbers in `reward.json`.
- **The authors' other benchmark is not here.** Full information gives every finding at once and asks only for the
  diagnosis. It has its own 80 patients and its own published number, so it is a set of its own, not another way of
  asking these patients. It is not built yet.
- **`made-up` invents four patients**, one of each disease, in the file shape of the real dataset. Nobody in it is
  real. Their laboratory test names come from the open MIMIC-IV demo through the authors' own `labs.py`, so that the
  clinic matches a request the same way it would for a real patient.

## The data

`full` needs MIMIC-IV-Ext-CDM 1.1 from PhysioNet, under its data use agreement. Version 1.0 has no
`pathology_ids.json`. MIMIC-IV itself is not needed. `made-up` needs only two files of the open MIMIC-IV demo.

## How it was tested

Its 4 tasks of the `made-up` set are the same, file for file, as the version of protocol 1, and they pass the eight
rules. The `full` set needs MIMIC-IV-Ext-CDM, which is not on this machine. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.
