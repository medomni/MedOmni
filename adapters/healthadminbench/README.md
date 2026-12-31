# HealthAdminBench

135 tasks of office work in a hospital: ask an insurer for approval, appeal a refused claim, or fax an equipment order. The agent works in a web browser, on four websites the authors built. By Bedi et al.; [paper](https://arxiv.org/abs/2604.09937), [code](https://github.com/som-shahlab/health-admin-bench).

```bash
medomni bench build --set healthadminbench/full
```

You need Docker and about 5 GB. All patients are made up by the authors. The websites run on your machine.

An LLM judges the notes the agent writes. The authors use GPT-5.4, through OpenRouter:

```bash
export JUDGE_API_KEY=<your OpenRouter key>
```

## What differs from the authors' version

- **Actions:** the agent runs a command, `hab`, for each action. In the authors' version it writes actions in a chat.
- **Pictures:** each screenshot is saved as a file. The agent must be able to open pictures.
- **Time:** a 2-hour limit comes on top of the authors' limit on steps.
- **Setting:** only the paper's main one: general hints, and screenshots without the page's text.

The websites, the browser code, the hints and the scoring code are the authors' own, unchanged.

## Good to know

- These are the authors' tasks v3, which their leaderboard uses. The paper reports an earlier version, so its numbers are not comparable.
- A task counts only when every check passes. "Subtask success" is the share of all checks passed.
- MedOmni's right answers pass every fixed check. No real judge has read their notes yet.
