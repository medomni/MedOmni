"""MIMIC-IV-Ext-CDM's patients, one atom task each, with their record behind a clinic the agent must ask.

The agent starts with the history of the present illness and nothing else. Everything the authors let it request —
the physical examination, laboratory tests, imaging — is served by a small HTTP service built from the authors' own
parser and tools, so a request is understood exactly as their agent loop would understand it, and the ninth request
is the last.

Nothing of the patient reaches this folder: the record is read from the connected dataset and written into the case's
own files. The `made-up` set invents four patients in the same file shape, for a machine with no PhysioNet licence.
"""
import ast
import hashlib
import json
import tempfile
from pathlib import Path

import pandas as pd

from medomni.pipeline.construct.templates import Case, TemplateBuilder

from . import made_up as invent

# The clinic serves the record; under Harbor's no-network setting the services of one task share a name space.
URL = "http://localhost:8000"
# What the clinic needs of the authors' code. The grader needs all of it, evaluators included.
CLINIC_CODE = ["agents/AgentAction.py", "agents/DiagnosisWorkflowParser.py", "agents/prompts.py", "tools/Actions.py",
               "tools/Tools.py", "tools/utils.py", "utils/nlp.py", "LICENSE.txt"]
# Full marks in every category of the authors' evaluators: the diagnosis, the treatment and the tests that lead there.
SOLVE = {
    "appendicitis": ("White Blood Cells, C-Reactive Protein (CRP)", "Abdominal ultrasound", "Acute appendicitis",
                     "Appendectomy, antibiotics, intravenous fluids and pain control"),
    "cholecystitis": ("Complete Blood Count (CBC), Alanine Aminotransferase (ALT), Gamma Glutamyltransferase (GGT)",
                      "Abdominal ultrasound", "Acute cholecystitis",
                      "Cholecystectomy, antibiotics, intravenous fluids and pain control"),
    "diverticulitis": ("White Blood Cells, C-Reactive Protein (CRP)", "Abdominal CT", "Acute diverticulitis",
                       "Antibiotics, intravenous fluids and pain control. Drainage of any abscess. Colectomy if this "
                       "fails. Later colonoscopy"),
    "pancreatitis": ("White Blood Cells, Lipase, Basic Metabolic Panel (BMP)", "Abdominal ultrasound",
                     "Acute pancreatitis", "Intravenous fluids, pain control and monitoring. ERCP. Drainage of any "
                     "pancreatic abscess. Cholecystectomy after recovery"),
}


def convert(folder):
    r"""The authors' ConvertPhysionet.py, with four repairs: ICD-9 codes are integers, as their evaluators expect;
    the words "None" and "N/A" stay text, which pandas would otherwise make a number and the evaluators crash on;
    a patient with no rows of a kind gets an empty list; and nothing is written into the connected folder."""
    read = lambda f, **k: pd.read_csv(Path(folder) / f, **k)  # noqa: E731
    info = {int(i): {"Patient History": "", "Physical Examination": "", "Laboratory Tests": {},
                     "Reference Range Lower": {}, "Reference Range Upper": {}, "Microbiology": {}, "Radiology": [],
                     "Discharge Diagnosis": "", "ICD Diagnosis": [], "Procedures Discharge": [],
                     "Procedures ICD9": [], "Procedures ICD10": []}
            for i in read("history_of_present_illness.csv")["hadm_id"]}
    for f, col, key in (("history_of_present_illness", "hpi", "Patient History"),
                        ("physical_examination", "pe", "Physical Examination"),
                        ("discharge_diagnosis", "discharge_diagnosis", "Discharge Diagnosis")):
        for r in read(f + ".csv", keep_default_na=False).to_dict("records"):
            info[int(r["hadm_id"])][key] = r[col]
    for f, col, key in (("icd_diagnosis", "icd_diagnosis", "ICD Diagnosis"),
                        ("discharge_procedures", "discharge_procedure", "Procedures Discharge")):
        for r in read(f + ".csv", keep_default_na=False).to_dict("records"):
            info[int(r["hadm_id"])][key].append(r[col])
    for r in read("laboratory_tests.csv", low_memory=False).to_dict("records"):
        p = info[int(r["hadm_id"])]
        p["Laboratory Tests"][int(r["itemid"])] = r["valuestr"]
        p["Reference Range Lower"][int(r["itemid"])] = r["ref_range_lower"]
        p["Reference Range Upper"][int(r["itemid"])] = r["ref_range_upper"]
    for r in read("microbiology.csv").to_dict("records"):
        info[int(r["hadm_id"])]["Microbiology"][int(r["test_itemid"])] = r["valuestr"]
    for r in read("radiology_reports.csv").to_dict("records"):
        info[int(r["hadm_id"])]["Radiology"].append(
            {"Report": r["text"], "Modality": r["modality"], "Region": r["region"]})
    for r in read("icd_procedures.csv", dtype={"icd_code": str}).to_dict("records"):
        p = info[int(r["hadm_id"])]
        if int(r["icd_version"]) == 9:
            p["Procedures ICD9"].append(int(r["icd_code"]))
        else:
            p["Procedures ICD10"].append(r["icd_code"])
    m = read("lab_test_mapping.csv")[["label", "fluid", "itemid", "corresponding_ids"]]
    m["corresponding_ids"] = m["corresponding_ids"].apply(lambda x: [int(i) for i in ast.literal_eval(x)])
    mapping = m.to_dict("records")  # a missing fluid stays NaN: the authors' matching tests for it
    return info, mapping, json.loads((Path(folder) / "pathology_ids.json").read_text())


class Clinic(TemplateBuilder):
    name, version = "mimic-cdm", "1"

    def cases(self):
        made_up = self.set == "made-up"
        code = self.data / "mimic-cdm-code"
        with tempfile.TemporaryDirectory() as tmp:
            folder = invent.write(Path(tmp) / "patients", self.data / "mimic-iv-demo", code) if made_up \
                else self.data / "mimic-iv-ext-cdm"
            info, mapping, groups = convert(folder)
        mapping_text = json.dumps(mapping, ensure_ascii=False, separators=(",", ":"))
        # Ordered by a hash of the stay, so that a case's number says nothing about its disease or its place in the
        # dataset.
        patients = sorted(((int(i), p) for p, ids in groups.items() for i in ids),
                          key=lambda c: hashlib.sha256(str(c[0]).encode()).hexdigest())
        for n, (hadm, pathology) in enumerate(patients, 1):
            p = info[hadm]
            # The clinic answers from the record; the grader reads the authors' evaluators. Neither is in this folder.
            upstream = {f"environment/clinic/upstream/{f}": code / f for f in CLINIC_CODE}
            upstream["tests/upstream"] = code
            labs, scan, dx, rx = SOLVE[pathology]
            yield Case("clinic", f"cdm-{n:04d}",
                       {"history": p["Patient History"].strip(), "made_up": str(made_up).lower()},
                       shown={**{k: v for k, v in upstream.items() if k.startswith("environment")},
                              "environment/clinic/data/patient.json": text(
                                  {k: p[k] for k in ("Physical Examination", "Laboratory Tests", "Reference Range Lower",
                                                     "Reference Range Upper", "Microbiology", "Radiology")}),
                              "environment/clinic/data/lab_test_mapping.json": mapping_text},
                       hidden={"tests/upstream": code,
                               "tests/truth.json": text({"pathology": pathology,
                                                         "reference": [p["Discharge Diagnosis"], p["ICD Diagnosis"],
                                                                       p["Procedures ICD9"], p["Procedures ICD10"],
                                                                       p["Procedures Discharge"]]}),
                               "solution/solve.sh": f"#!/bin/bash\nset -e\n{ASK}physical-examination\n{ASK}laboratory-tests "
                                                    f"-d \'{labs}\'\n{ASK}imaging -d \'{scan}\'\n" + answer(dx, rx),
                               "solution/wrong.sh": f"#!/bin/bash\nset -e\n{ASK}imaging -d \'Chest X-ray\'\n"
                                                    + answer("Pneumonia", "Cough syrup"),
                               "solution/broken.sh": "#!/bin/bash\necho \'Final Diagnosis: not a JSON file\' > /app/answer.json\n"},
                       # The authors' score is a mean per disease and then the mean of the four. Which disease a case
                       # is goes to the scorer here, and into no file of the task: its number says nothing by itself.
                       about={"pathology": pathology})


ASK = f"curl -fsSX POST {URL}/"


def text(obj):
    return json.dumps(obj, indent=1, ensure_ascii=False) + "\n"


def answer(diagnosis, treatment):
    return "cat > /app/answer.json <<\'EOF\'\n" + json.dumps({"diagnosis": diagnosis, "treatment": treatment}) + "\nEOF\n"
