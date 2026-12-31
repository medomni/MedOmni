{{description}}

---

## How this task is run here

- The data is in `/workspace/data/`: `train.csv` (labelled), `test.csv` (inputs only) and `sample_submission.csv`.
- Train any model you like inside this container. There is no network.
- Write these three files to `/workspace/`:
    - `submission.csv` (**required**): one row per row of `test.csv`, the id column first and in the same order, plus the prediction columns named as in `sample_submission.csv`.
    - `solution.py`: the training and inference code you ran.
    - `metrics.json`: your own run statistics, in any shape.
- The grader is the authors' own `grade.py` for this task, run in a separate container on held-out labels you cannot see.
