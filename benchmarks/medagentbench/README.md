# MedAgentBench

300 tasks on a record server: 10 questions, 30 cases each. By Jiang et al.; [paper](https://arxiv.org/abs/2501.14654), [code](https://github.com/stanfordmlgroup/MedAgentBench).

```bash
medomni bench build --set medagentbench/full
```

You need Docker and about 7 GB for the authors' server image. The data is open, and MedOmni downloads it.

## What differs from the authors' version

- **Tools:** the agent calls the record server over HTTP. In the authors' version it writes GET and POST lines in a chat.
- **Orders:** the server keeps its own record of what the agent looked up and ordered, and the scoring code reads that record. The authors read it from the chat.
- **Turns:** a 30-minute limit replaces the authors' limit of 8 rounds.
- **Wording:** two of the 300 questions had a straight apostrophe and now have a curly one, like the other 28 of their kind.

The scoring code itself is the authors' file, unchanged. They keep it out of their repository, so MedOmni ships no copy and downloads Harbor's.

## Good to know

An agent that only answers `[]` gets credit on some tasks, because the authors' scoring code accepts "no order placed" there.

## How it was tested

Its 10 tasks of the `small` set are the same, file for file, as the version of protocol 1, and they pass the eight rules. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, no answer and a wrong one 0, and a malformed one 10. That is one
task of ten, where the authors count only that nothing was ordered and do not read the answer. No agent with a model
has been run on it.
