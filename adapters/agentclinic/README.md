# AgentClinic

365 cases in a simulated clinic. The agent is the doctor: it questions a patient, orders tests and gives a diagnosis within 20 questions. By Schmidgall et al.; [paper](https://arxiv.org/abs/2405.07960), [code](https://github.com/SamuelSchmidgall/AgentClinic).

```bash
medomni bench build --set agentclinic/full
```

You need Docker. The data is open, and MedOmni downloads it. The 15 case images belong to NEJM, so check its terms for your use.

## The models it needs

The patient, the measurement reader and the judge are LLMs. The authors use GPT-4 for all three, as `gpt-4-turbo-preview`. It is an old model, so you may have to name another one.

| Setting | For the patient and the reader | For the judge |
|---|---|---|
| Key, always needed | `SIMULATOR_KEY` | `JUDGE_KEY` |
| Model | `SIMULATOR_MODEL` | `JUDGE_MODEL` |
| Address | `SIMULATOR_URL` | `JUDGE_URL` |

**MedOmni checks and records the judge only.** Write down which simulator you used, because another patient can give another score. Each trial's `detail.json` names it.

## The score

The score is the accuracy on AgentClinic-MedQA, the 107 cases the paper scores. The other cases are reported as parts, since the authors score each case set on its own.

| Tasks | Cases |
|---|---|
| `medqa` | 215: the 107 of the paper and 108 the authors added later |
| `nejm` | 15, with the image from the start |
| `nejm-request` | the same 15, with the image on request |
| `nejm-ext` | 120, without images, as in the authors' code; 15 of them are the cases above |

## What differs from the authors' version

- **Talking:** the agent sends each line to the clinic over HTTP. In the authors' version the doctor is a chat model in a loop.
- **The count of questions:** the authors tell the doctor after every turn. Here the agent can ask for it.
- **Images:** the agent gets the image as a file. The authors' code also sends it to the model, but then asks again without it and keeps that answer.
- **Length:** the authors cut the doctor's lines at 200 tokens. Here they have no limit.
- **Time:** there is a limit of 60 minutes.

The patient, the measurement reader and the scoring are the authors' own code, unchanged.

## Not here

- **MIMIC-IV cases:** they need access to MIMIC-IV, and the authors do not publish the file.
- **Biased patients and doctors:** the authors' 23 bias prompts are not here yet.
