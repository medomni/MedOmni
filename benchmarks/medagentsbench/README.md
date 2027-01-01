# MedAgentsBench

891 hard multiple-choice medical questions, from 10 existing question sets. By Tang, Shao et al.; [paper](https://arxiv.org/abs/2503.07459), [code](https://github.com/gersteinlab/MedicalAgentsBench).

```bash
medomni bench build --set medagentsbench/full
```

You need Docker. The data is open, and MedOmni downloads it.

It is not [MedAgentBench](../medagentbench/README.md), without the s, which is about a record server. The authors now also write MedicalAgentsBench.

## The score

The accuracy on each source dataset, then the plain average of nine of them, so each dataset counts the same whatever its size. The authors leave AfriMedQA (31 questions) out of the average and out of the paper. Its accuracy is shown beside the others.

## What differs from the authors' version

- **Answer:** the agent writes its letter to a file, and only the letter counts. The authors had gpt-4o-mini read the letter from the reply.
- **Prompt:** the authors' zero-shot prompt, plus one line that says where to write the letter. Their nine agent methods are not here: your agent takes their place.
- **No answer:** it counts as wrong. The authors leave such a run out of their tables.

The scoring code is the authors' own, unchanged.

## Good to know

- This is the authors' October 2026 revision. They corrected nine questions and removed three, so scores from the paper, on 862 questions, can't be compared with these.
- Nineteen questions are in their dataset twice, and one more is in two datasets. All are kept, as the authors score them.
- They left some questions as they are that a [reader's report](https://github.com/gersteinlab/MedicalAgentsBench/issues/8) calls ambiguous or wrong.
- The answers are public on the web. An agent that can search may find them.

## Licences

The authors release everything under MIT, and MedOmni ships none of the questions. The source datasets have terms of their own:

| Source | Questions | Its own licence |
|---|---|---|
| MedQA, PubMedQA, MMLU, MedXpertQA | 472 | MIT |
| MedMCQA, MMLU-Pro | 200 | MIT or Apache 2.0, by where you get it |
| MedExQA | 100 | CC BY-NC-SA 4.0 |
| AfriMedQA | 31 | CC BY-NC-SA 4.0 on GitHub, CC BY-SA 4.0 on Hugging Face, where it needs a sign-in |
| MedBullets | 88 | none stated |

## How it was tested

Its 20 tasks of the `small` set are the same, file for file, as the version of protocol 1, and they pass the eight rules. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.
