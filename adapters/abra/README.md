# ABRA

655 tasks for an agent that works in a radiology viewer: move to a slice, set the window, read the study's data, outline a lung nodule, find a new lesion between two scans, or write a breast MRI report. The scans are real and open. By Maksudov et al.; [paper](https://arxiv.org/abs/2605.11224), [code](https://github.com/Luab/ABRA), MIT licence.

Get the images first. No account is needed:

```bash
python fetch.py <folder> small        # 1.5 GB, or "full": 42 GB
medomni bench data connect abra-images --version 1 --path <folder>
medomni bench build --set abra/small  # or abra/full
```

Keep the folder on the same disk as your MedOmni workspace, so the images are not copied. You need Docker, and about 3 GB for its images. The viewer runs on your machine.

The images keep their own licences: LIDC-IDRI CC BY 3.0, NLST CC BY 4.0, and Duke breast MRI CC BY-NC 4.0, which rules out commercial use. Do not try to identify the patients.

## What differs from the authors' version

- **Tools:** the agent runs a command, `abra`, for each tool. In the authors' version the model calls the tools directly. One command is one turn.
- **Viewer state:** the authors put the viewer's state, and the image of a "what is this image?" task, into the prompt. Here `abra` with no arguments shows them.
- **Pictures:** each picture is saved as a file. The agent must be able to open pictures.
- **Images:** they come from the Imaging Data Commons. The authors download the same files from The Cancer Imaging Archive.
- **Viewer:** each task has a viewer of its own, with only its own studies. The agent reaches the tools and nothing behind them.
- **Time:** a 1-hour limit comes on top of the authors' limit on turns.

The tasks, the viewer, the tools and the scoring code are the authors' own, unchanged.

## Good to know

- The authors share the program that writes the tasks, not the tasks. It gives 655, as in the paper.
- The scoring code is newer than the paper: a mark a few slices off now earns part of the points. The paper's numbers are therefore not exactly comparable.
- A wrong answer still earns points for planning and execution, up to half of the total. Read the outcome too.
- In the LIDC-IDRI scans, the radiologists' outlines are loaded in the viewer, as in the authors' version. An agent may see them.
- When the authors' scoring can't read an agent's arguments, the task counts as 0.
- Setting the window straight after changing the series can fail now and then, because the viewer is still loading. It is the authors' viewer; trying again works.
