# HEARTS

1,455 questions about health recordings: glucose sensors, coughs, speech and breathing. The agent classifies, measures, fills gaps or forecasts. By Li et al.; [paper](https://arxiv.org/abs/2603.06638), [code](https://github.com/yang-ai-lab/HEARTS), [cases](https://huggingface.co/datasets/yang-ai-lab/HEARTS).

```bash
medomni bench build --set hearts/full
```

You need Docker and about 8 GB of disk. The data is open, and MedOmni downloads it (1.3 GB, in 1,455 files, so the first build is slow).

## What is here

The authors describe 110 tasks on 16 datasets. They have released the cases and the code of 30 tasks, on 5 datasets. All of those are here.

| Dataset | Tasks | Cases | Licence of the recordings |
|---|---|---|---|
| CGMacros, glucose and meals | 14 | 683 | CC BY-NC-SA 4.0, not for commercial use |
| CoughVID, coughs | 6 | 272 | CC BY 4.0 |
| Coswara, coughs and speech | 5 | 250 | CC BY 4.0 |
| Harespod, breathing at altitude | 4 | 200 | CC BY 4.0 |
| VCTK, speech | 1 | 50 | CC BY 4.0 |

These cases match HEARTS-Lightening, the smaller version that the authors now use as their standard.

## The score

The authors' code scores each task over all its cases: accuracy, or closeness to the true numbers (sMAPE). The tasks of a category are averaged, then the four categories: perception, inference, generation and deduction.

**It is not comparable with the paper or the leaderboard**, which cover all 110 tasks. Deduction has only one task here, and that task is a quarter of the score.

## What differs from the authors' version

- **Answer:** the agent writes it to a file. In the authors' version it is the last message of a chat.
- **Agent:** any agent. The authors use their own, which writes Python in a loop of at most 50 steps. Here there is a limit of 30 minutes, and an agent that runs out of time has given no answer.
- **Packages:** the signal and statistics packages of the authors' environment, without PyTorch and their LLM tools.
- **Internet:** none, because the answers are public.
- **Speakers:** VCTK questions name the speaker's accent. The authors don't release that table, so the three speakers' lines are copied from [VCTK 0.92](https://doi.org/10.7488/ds/2645) (Yamagishi et al., CC BY 4.0).
- **A fix:** the 14 CGMacros tasks stop with an error in the released code, which passes one argument too many. Here that argument is dropped.

The input files, the questions and the scoring come from the authors' own code, unchanged. It has no licence, so MedOmni downloads it and ships no copy.

## Good to know

- **Answers that can't be read are left out, not counted as wrong.** This is the authors' rule. An agent that answers only the easy cases can score high, so look at "unread answers" beside the score.
- In two tasks, the time out of range and the fasting glucose, `98` is not read and `98.0` is. This is the authors' rule too.
- A task's own reward is the authors' measure on that one case. The score is not the mean of the rewards. One right answer earns 0, in `cgmacros-meal-time-localization-28`: the true value is 0, and sMAPE skips zeros.
- Two pairing questions call a column "respiration"; in the files it is `rsp`.

## Not here

The other 80 tasks: the authors have released neither their cases nor their code.

| Data | Tasks |
|---|---|
| Open: VitalDB 10, Capture24 7, GazeBase 5, PERG-IOBA 5, GrabMyo 2, Shanghai Diabetes 2, PAMAP2 1 | 32 |
| Needs access: SHHS 24, PhyMER 10, Bridge2AI-Voice 8, GLOBEM 6 | 48 |
