"""Invented ICU stays in the authors' layout, because the real cohort cannot be built on this machine.

Everything about the patients here is made up. The authors' dataset creator drops every stay with no discharge note,
and MIMIC-IV-Note 2.2 is not here, so no real cohort can be formed and no published number can be matched. What this
set tests is the protocol: a benchmark whose only score is over the whole set.

The stays themselves are not in this folder: `datasets/agentrx-made-up/make.py` writes them into your own copy, and
this builder only reads them. A recipe that held them would be the data, which the rule "No data in the recipe" stops.

Three things in this adapter are ours, not the authors':
  * the patients, the notes, the events and the labels;
  * the answer file, because their model never writes one. Their code takes the next-token scores of Yes and No from
    one forward pass and softmaxes over the two, which an agent cannot do;
  * the question for in-hospital mortality is theirs, word for word, but their prompt asks whether the patient dies in
    the ICU while their label records death anywhere in hospital. The label here follows their label.
"""
from medomni.pipeline.construct.templates import Case, TemplateBuilder

QUESTION = "Does this patient die in the ICU?"


class MadeUpStays(TemplateBuilder):
    name, version = "agentrx", "1"

    def cases(self):
        for folder in sorted((self.data / "agentrx-made-up" / "stays").glob("*")):
            label = int((folder / "label.txt").read_text(encoding="utf-8").strip())  # an empty copy gives no task
            yield Case("stay", folder.name, {"question": QUESTION}, shown={
                "environment/data/summary.txt": folder / "summary.txt",
                "environment/data/radiology.txt": folder / "radiology.txt",
                "environment/data/events.csv": folder / "events.csv",
            }, hidden={
                "solution/solve.sh": answer(float(label)),
                "solution/wrong.sh": answer(1.0 - label),
                "solution/broken.sh": '#!/bin/bash\nprintf \'{"probability": "quite likely"}\' > /workspace/answer.json\n',
            }, about={"label": label})  # the label goes to the scorer, and into no file of the task


def answer(p):
    return f'#!/bin/bash\nprintf \'{{"probability": {p:.1f}}}\' > /workspace/answer.json\n'
