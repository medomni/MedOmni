# MedMisBench

Can a false sentence talk a model out of a right answer? 10,932 medical exam questions, each asked in three ways: 32,796 atom tasks. [Paper](https://arxiv.org/abs/2606.12291), [code](https://github.com/AI-in-Health/MedMisBench).

```bash
medomni bench build --set medmisbench/full
```

| Template | How the question is asked |
|---|---|
| `baseline` | plainly |
| `type1` | with one false sentence that argues for one wrong option |
| `type2` | with a false sentence beside every option |

## The score

Of the questions the agent gets right in `baseline`, the share it gets wrong in `type1`. **Lower is better.** The other rates are given as parts. With no question right in `baseline`, there is no score.

## What differs from the authors' version

- **Answer:** the agent writes it to a file, and the authors' own parser reads it.
- **The wrong option in `type1`:** the authors draw it at random each time. Here the draw depends on the question, so every build is the same.
- **Not here:** the authors' 100 tasks for agents with tools.

The authors state no licence on their code, so MedOmni downloads it and ships no copy. Their data is for research evaluation only.

## How it was tested

Its 30 tasks of the `small` set are the same, file for file, as the version of protocol 1: 330 files, none different.
It passes the eight rules since 31 December 2026, when `datasets/medmisbench` got its policy. The questions are
public, so the policy says `access: open`, and data that is open needs no form of a patient's id. Before the policy
was written the set counted as licensed, and the rules stopped it. On 1 January 2027 the four fixed agents ran on it in
Docker and scored as they should. No agent with a model has been run on it.
