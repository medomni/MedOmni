# CodeClinic

5,670 questions about intensive care patients, such as "What is this patient's renal SOFA component score during their first 24 hours in the ICU?". The agent writes code to find the answer in raw hospital tables. By Ossowski et al.; [paper](https://arxiv.org/abs/2605.09675), [code](https://github.com/tossowski/CodeClinic).

```bash
medomni bench build --set codeclinic/full
```

You need Docker and about 4 GB of disk. The data is open, and MedOmni downloads it (16 MB, from a slow server).

## What is here

The authors use all of MIMIC-IV, which needs a data use agreement. Here their own scripts run on its [open demo](https://physionet.org/content/mimic-iv-demo/2.2/): real records of 100 patients.

| | Paper | Here |
|---|---|---|
| Clinical concepts | 63 | 63 |
| Questions for each concept | 5 | 5 |
| Patients for each question, to test on | 180 | 18 |
| Test questions in all | 56,700 | 5,670 |

**The score is not comparable with the paper**, because the patients are others.

## The score

The share of right answers in each concept, averaged over the 63 concepts. It is also given for each level: 1 is read from the records, 2 is built on level 1, and 3+ is built on those, such as SOFA.

## What differs from the authors' version

- **Patients:** a tenth for each question. With the authors' number, the first question of a concept would use up the whole demo.
- **Hidden tables:** the agent sees the raw tables only, as the paper says. The authors' code opens a database that also holds the finished tables the answers come from.
- **Two tables:** the authors' build script leaves out `arb` and `code_status`. Their SQL is in the repository, so it is run here too.
- **Running code:** the agent calls `run_python`, which is the authors' own session. In their version it writes code in a chat.
- **Turns:** a 30-minute limit replaces the authors' limit of 15 rounds. An agent that runs out of time has not answered, and the task counts 0.

The questions, the answers and the scoring come from the authors' own code, unchanged. It has no licence, so MedOmni downloads it and ships no copy.

## Good to know

- **No answer is often right.** The authors read a missing answer as 0, and 0 also stands for "never happened". An agent that says nothing is right on 2,926 of the 5,670 questions (52%). For this reason `bench check` does not pass on the full set. The small set has none of these questions.
- An answer may be off by less than 0.01. The paper says 1%, but the code does not do that.
- For 625 questions the record holds no value, and the right answer is `VERDICT: None`. As in the authors' version, the question doesn't say so.
- The question speaks of saved functions and guidelines. There are none, as in the authors' "zeroshot" runs.

## Not here

- **Surveillance**, the authors' other task: a decision every 4 hours of a stay. They have not released the code that makes its answers.
- **The function library**, which the authors had a model write from training questions. Its files quote patients of the full MIMIC-IV, so they can't be used with open data.
