# HealthAgentBench

75 tasks over nine kinds of health data. The eight EHR Data Quality tasks are vendored here: each gives the agent a
copy of the MIMIC-IV demo tables with errors planted in them, and asks it to flag every bad row.

- **Two templates, plain and hard.** The authors ship each of the four error kinds twice, so the way of asking is
  the template and the error kind is the case.
- **The authors already ship Harbor tasks.** So this benchmark converts nothing. The case brings their `environment/`,
  `tests/` and `solution/` unchanged, and the template holds two blanks: the whole instruction, and the whole
  `task.toml`. The template/case split has nothing to do here, which is a finding, not a design.
- **Their grader decides the reward.** `tests/test.sh` is theirs: pytest, pass or fail, 1.0 or 0.0.
- **8 of 75 tasks.** The six Compositional QA tasks need the authors' own bootstrap container to stage the data
  before the agent's image is built, and the protocol has no place for a step like that. The other 61 need CT-RATE,
  EHRSHOT, MRNet, CAMELYON16, TCGA slides, MIMIC-CXR or MSK-CHORD, none of which are on this machine.
- **Their tasks let the agent reach model APIs.** `task.toml` keeps the authors' `[agent] network_mode = "allowlist"`,
  because changing it would change the benchmark. Nothing here needs it: the four fixed agents call no model.

## How it was tested

Its 8 tasks are the same, file for file, as the version of protocol 1, and they pass the eight rules. On 1 January 2027 the four fixed agents
ran on them in Docker: the right answer scores 100, and no answer, a wrong one and a malformed one score 0. No agent
with a model has been run on it.
