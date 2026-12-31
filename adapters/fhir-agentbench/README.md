# FHIR-AgentBench

2,931 questions about single patients, answered from hospital records in the FHIR format. By Lee et al.; [paper](https://arxiv.org/abs/2509.19319), [code](https://github.com/glee4810/FHIR-AgentBench).

```bash
export OPENAI_API_KEY=<your key>
medomni bench build --set fhir-agentbench/full
```

You need Docker and about 2 GB of disk. The records are the open demo of MIMIC-IV, and MedOmni downloads them. PhysioNet can be slow, so the first build may take half an hour.

## The judge

An LLM reads each answer and says whether it is right: OpenAI's o4-mini, as in the paper. That is two paid calls for each question. To use a model of your own, set these before you build:

```bash
export OPENAI_BASE_URL=http://<this machine's address>:8000/v1 JUDGE_MODEL=openai/<its name>
```

## What differs from the authors' version

- **Record server:** a small read-only server over the same records. The authors load them into a Google Cloud FHIR store, which needs a paid account. It knows the common search parameters and refuses the others.
- **Tools:** the agent calls the server over HTTP and works in a shell. The authors give their agents Python functions, worked examples and 32,000 tokens of context.
- **Turns:** a 30-minute limit replaces the authors' limit of 30 rounds. An agent that runs out of time gets no credit.
- **Records found:** precision and recall count every record the server gave the agent. In the authors' agents, a second search for the same type replaces the first.
- **Judge failure:** the authors count an answer as wrong when the judge can't be reached. Here the task has no score, and you can run it again.

The questions, the answers and the scoring script are the authors' own, unchanged.

## Good to know

- 701 questions have no answer in the records. An agent that says so is right.
- The authors' answers say `1` for yes and `0` for no.
- The questions and the code are under CC-BY-4.0, the records under the Open Database License.
