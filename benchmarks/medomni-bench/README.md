# MedOmni-Bench

MedOmni's own benchmark: can an agent make a clinical prediction from a patient's record, when the record holds
signals, images and tables and not only text? 35 questions over four datasets, each asked of 20 patients.

```bash
medomni bench run --agent stand-in --set medomni-bench/first-run
```

The `first-run` set needs no licence and no key: it runs on generated data, so anyone can see how a run works.
Every other set needs your own copy of the datasets below.

## The questions

| Dataset | Questions | What it holds |
|---|---|---|
| MIMIC-IV | 9 | an intensive care record: tables, notes and radiology reports |
| BDSP | 6 | a night of sleep: EEG and the other signals of a sleep study |
| AI-READI | 15 | eye images, continuous glucose, a wearable and questionnaires |
| VitalDB | 5 | an operation: the monitor's waveforms, minute by minute |

## The sets

| Set | Tasks | Data |
|---|---|---|
| `v1` | 600 | your own copy of MIMIC-IV, BDSP and AI-READI |
| `vitaldb-v2` | 100 | your own copy of VitalDB |
| `modality-ladder` | 5 questions at a larger cohort | your own copies |
| `first-run` | 60 | generated, a dummy test |
| `smoke-dummy`, `mimic-iv-dummy` | one pair per question, and the 9 MIMIC-IV ones | generated, a dummy test |

A dummy test is generated data in the shape of the real dataset. No patient is in it, nothing is learned from it, and
its scores are never shown beside real ones.

## The score

Each question has its own measure: AUC, a weighted agreement (QWK) or a mean error (MAE). **There is no overall
number.** Averaging a mortality AUC with a creatinine error would say nothing, so MedOmni-Bench reports one score per
question and refuses to invent a single one.

## How it is built

The tasks are not in this repository; the recipe that makes them is. Your copy of the data and the files under
`questions/` give the same 600 tasks in any lab, which the fingerprint proves. What the agent may see is cut off at
the moment of the prediction. Fields that give the answer away are removed, but not all of them yet: see the next part.

## Known leaks

Six of the 35 questions show the agent the answer, or much of it. A high score on them may mean that the agent found
the answer in the record, and not that it predicted it. Read these six apart from the others.

| Question | What the agent can see |
|---|---|
| `aireadi_depression-lifestyle` | The ten questionnaire answers that add up to the true score |
| `aireadi_cognitive-function-retinal`, `aireadi_cognitive-score-metabolic` | Nine parts of the same cognitive test, worth 20 of its 30 points |
| `aireadi_diabetes-retinal`, `aireadi_diabetes-diagnosis-biopsycho` | HbA1c, and the answers about diabetes treatment |
| `mimic-iv_ckd-staging` | For some patients, diagnosis codes that name kidney disease |

Version 0.3.3 has the same leaks. The questions stay as they are in 0.4.0, so that scores can be compared with 0.3.3.
A fix changes the tasks, so it comes with a new version of them.

## How it was tested

- Its 600 tasks and the 100 VitalDB ones build from the real data on this machine, the same file for file as in
  version 0.3.3.
- Its 60 generated tasks pass the eight rules and run through Harbor. An agent that is always right scores 1.0 on
  each question, and one that is always wrong scores 0.0.
- Every visible field of the 35 questions was compared with the answers, one field at a time, on 20 patients each. The
  leaks it confirmed are in the table above. A leak spread over several fields can still be missed.
- A missing or malformed answer scores as chance, and the run goes on.
