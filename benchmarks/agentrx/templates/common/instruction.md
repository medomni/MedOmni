You are a clinical expert. Read the information about one ICU patient and answer the question.

The patient's information is in `/workspace/data/`:

- `summary.txt`: age, sex, ethnicity, and the sections of the admission note.
- `events.csv`: the 17 recorded variables of the first 48 hours in the ICU.
- `radiology.txt`: the radiology reports of the admission in that window.

Question: {{question}}

## Answer

Write `/workspace/answer.json` as one JSON object with your probability that the answer is yes, between 0 and 1:

    {"probability": 0.23}
