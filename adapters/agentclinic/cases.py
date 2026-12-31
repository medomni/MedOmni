"""The authors' cases. What each of their agents may see is kept apart: the doctor's line goes into the question, the
patient's and the test results into the clinic, and the diagnosis only into the tests and the right answer."""
import argparse
import json
import shutil
from pathlib import Path

HERE = Path(__file__).parent
#: template -> the authors' dataset. They show the image for NEJM only, at the start or on request.
DATASETS = {"medqa": "medqa_extended", "nejm": "nejm", "nejm-request": "nejm", "nejm-ext": "nejm_extended"}
#: MedQA's first 107 cases are the original AgentClinic-MedQA; NEJM extended's first 15 are the NEJM cases.
SMALL = {"medqa": (0, 1, 2, 3, 107, 108, 109), "nejm": (0, 1, 2), "nejm-request": (3, 4, 5), "nejm-ext": (15, 16, 17)}


def parts(dataset, case):
    """(the doctor's line if it differs by case, what the clinic may know, the diagnosis)"""
    if dataset == "medqa_extended":
        osce = case["OSCE_Examination"]
        hidden = {**{k: osce[k] for k in ("Objective_for_Doctor", "Patient_Actor", "Physical_Examination_Findings", "Test_Results")}, "Correct_Diagnosis": ""}
        return {"objective": osce["Objective_for_Doctor"]}, {"OSCE_Examination": hidden}, osce["Correct_Diagnosis"]
    hidden = {"question": "", "image_url": "", "answers": [{"text": "", "correct": True}], "patient_info": case["patient_info"], "physical_exams": case["physical_exams"]}
    return {}, hidden, next(a["text"] for a in case["answers"] if a["correct"])


ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()
source = a.data / "agentclinic"
with open(a.out / "cases.jsonl", "w") as cases:
    for template, dataset in DATASETS.items():
        for n, line in enumerate((source / f"agentclinic_{dataset}.jsonl").read_text().splitlines()):
            if a.set == "small" and n not in SMALL[template] or a.set == "medqa" and (template != "medqa" or n >= 107):
                continue
            case, name = json.loads(line), f"{n:03}"
            values, hidden, diagnosis = parts(dataset, case)
            cases.write(json.dumps({"template": template, "case": name, "values": values}) + "\n")
            files = a.out / "files" / f"{template}-{name}"
            clinic, tests, solution = files / "environment/clinic", files / "tests", files / "solution"
            for folder in (clinic, tests, solution):
                folder.mkdir(parents=True)
            for folder in (clinic, tests):
                shutil.copyfile(source / "agentclinic.py", folder / "agentclinic.py")
                shutil.copyfile(HERE / "authors.py", folder / "authors.py")
            (clinic / "case.json").write_text(json.dumps({"dataset": dataset, "scenario": hidden}))
            (tests / "case.json").write_text(json.dumps({"diagnosis": diagnosis}))
            (solution / "diagnosis.txt").write_text(diagnosis)
            if dataset == "nejm":
                image = case["image_url"].split("id=")[1].split("&")[0] + ".jpg"
                shutil.copyfile(a.data / "agentclinic-nejm-images" / image, (clinic if template == "nejm-request" else files / "environment") / "image.jpg")
