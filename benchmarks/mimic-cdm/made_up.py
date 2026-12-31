"""Four invented patients in the file shape of MIMIC-IV-Ext-CDM 1.1. Nobody real. The test names come from the open MIMIC-IV demo, through the authors' labs.py."""
import ast, importlib, json, shutil, sys, tempfile, types
from pathlib import Path

import pandas as pd

NORMAL = {51221: ("41.0 %", 37, 52), 51222: ("13.9 g/dL", 12, 17.5), 51265: ("250.0 K/uL", 150, 440), 51279: ("4.6 m/uL", 4.2, 5.9),
          50983: ("139.0 mEq/L", 133, 145), 50971: ("4.1 mEq/L", 3.3, 5.1), 50902: ("102.0 mEq/L", 96, 108), 50882: ("25.0 mEq/L", 22, 32),
          51006: ("14.0 mg/dL", 6, 20), 50912: ("0.8 mg/dL", 0.5, 1.2), 50931: ("101.0 mg/dL", 70, 105), 50893: ("9.1 mg/dL", 8.4, 10.3),
          50861: ("21.0 IU/L", 0, 40), 50878: ("23.0 IU/L", 0, 40), 50863: ("70.0 IU/L", 35, 130), 50885: ("0.6 mg/dL", 0, 1.5),
          50956: ("30.0 IU/L", 0, 60), 51000: ("110.0 mg/dL", 0, 149), 51301: ("8.0 K/uL", 4, 11)}
CASES = {
    "appendicitis": dict(id=90000001, hpi="Invented patient A. Adult with one day of pain that began near the navel and moved to the right lower abdomen, with nausea and no appetite. No previous surgery.",
        pe="Invented. Temp 38.1 HR 98 BP 121/74 RR 16 SpO2 99% RA. Abdomen soft, tender in the right lower quadrant with rebound. No masses.",
        labs={51301: ("15.7 K/uL", 4, 11), 50889: ("61.0 mg/L", 0, 5)},
        rads=[("CT", "Abdomen", "CT ABD & PELVIS WITH CONTRAST", "Invented. Tubular structure at the base of the cecum measuring 12 mm with wall thickening and surrounding fat stranding. No free air."),
              ("Radiograph", "Chest", "CHEST (PA & LAT)", "Invented. Lungs are clear.")],
        dx="acute appendicitis", icd=["Acute appendicitis without mention of peritonitis"], proc="Laparoscopic appendectomy", codes=[("4701", "Laparoscopic appendectomy", 9)]),
    "cholecystitis": dict(id=90000002, hpi="Invented patient B. Adult with two days of steady right upper abdominal pain after a heavy meal, with vomiting and fever.",
        pe="Invented. Temp 38.4 HR 102 BP 130/80 RR 18 SpO2 98% RA. Abdomen tender in the right upper quadrant with arrest of breathing on palpation.",
        labs={51301: ("14.2 K/uL", 4, 11), 50861: ("77.0 IU/L", 0, 40), 50927: ("120.0 IU/L", 8, 61)},
        rads=[("Ultrasound", "Abdomen", "LIVER OR GALLBLADDER US", "Invented. Distended gallbladder with wall thickening to 6 mm, pericholecystic fluid and several shadowing stones."),
              ("Ultrasound", "Abdomen", "ABDOMEN US (REPEAT)", "Invented. Unchanged distended gallbladder."), ("MRCP", "Abdomen", "MRCP", "Invented. No stone in the common bile duct.")],
        dx="acute cholecystitis", icd=["Acute cholecystitis"], proc="Laparoscopic cholecystectomy", codes=[("0FT44ZZ", "Resection of Gallbladder, Percutaneous Endoscopic Approach", 10)]),
    "diverticulitis": dict(id=90000003, hpi="Invented patient C. Older adult with three days of left lower abdominal pain, constipation and low fever.",
        pe="Invented. Temp 37.9 HR 88 BP 138/82 RR 16 SpO2 97% RA. Abdomen tender in the left lower quadrant without guarding.",
        labs={51301: ("13.1 K/uL", 4, 11), 50889: ("88.0 mg/L", 0, 5)},
        rads=[("CT", "Abdomen", "CT ABD & PELVIS WITH CONTRAST", "Invented. Segmental wall thickening of the sigmoid colon with outpouchings and pericolonic fat stranding. No abscess, no free air.")],
        dx="acute uncomplicated diverticulitis", icd=["Diverticulitis of colon (without mention of hemorrhage)"], proc="None", codes=[]),
    "pancreatitis": dict(id=90000004, hpi="Invented patient D. Adult with sudden upper abdominal pain going through to the back, with repeated vomiting. Known gallstones.",
        pe="Invented. Temp 37.4 HR 110 BP 112/70 RR 20 SpO2 96% RA. Abdomen tender in the epigastrium, mildly distended.",
        labs={50956: ("2100.0 IU/L", 0, 60), 50867: ("900.0 IU/L", 0, 100), 51301: ("12.5 K/uL", 4, 11)},
        rads=[("Ultrasound", "Abdomen", "LIVER OR GALLBLADDER US", "Invented. Gallstones without wall thickening. The pancreas is enlarged and partly hidden by gas."),
              ("CT", "Abdomen", "CT ABD & PELVIS WITH CONTRAST", "Invented. Enlarged pancreas with peripancreatic fluid. No necrosis.")],
        dx="acute biliary pancreatitis", icd=["Acute pancreatitis", "Biliary acute pancreatitis without necrosis or infection"], proc="ERCP with stone extraction", codes=[("0FC98ZZ", "Extirpation of Matter from Common Bile Duct, Via Natural or Artificial Opening Endoscopic", 10)]),
}


def lab_test_mapping(demo, UP):
    """The authors' generate_lab_test_mapping() on the demo's test dictionary. Their count filter is skipped: the demo has too few patients for it."""
    tree = ast.parse((UP / "utils/nlp.py").read_text())
    fn = next(n for n in tree.body if getattr(n, "name", "") == "extract_short_and_long_name")
    nlp = types.ModuleType("utils.nlp")
    exec("import re\n" + ast.unparse(fn), nlp.__dict__)  # nlp.py itself loads a large language model on import
    utils = types.ModuleType("utils")
    utils.nlp = nlp
    keep = {k: sys.modules.pop(k) for k in list(sys.modules) if k.split(".")[0] in ("utils", "tools", "dataset")}
    sys.modules.update({"utils": utils, "utils.nlp": nlp})
    sys.path.insert(0, str(UP))
    sys.dont_write_bytecode, was = True, sys.dont_write_bytecode
    try:
        labs = importlib.import_module("dataset.labs")
        with tempfile.TemporaryDirectory() as t:
            hosp = Path(t) / "hosp"
            hosp.mkdir()
            items = pd.read_csv(demo / "hosp/d_labitems.csv.gz").dropna(subset=["label"])
            items["count"] = 1
            items.to_csv(hosp / "d_labitems_min_1.csv", index=False)
            m = pd.read_csv(demo / "hosp/microbiologyevents.csv.gz")[["test_itemid", "test_name"]].drop_duplicates().sort_values(["test_itemid", "test_name"])
            m.to_csv(hosp / "microbiologyevents.csv", index=False)
            labs.generate_lab_test_mapping(t)
            return pd.read_pickle(hosp / "lab_test_mapping.pkl")
    finally:
        sys.path.remove(str(UP))
        sys.dont_write_bytecode = was
        for k in [k for k in sys.modules if k.split(".")[0] in ("utils", "tools", "dataset")]:
            del sys.modules[k]
        sys.modules.update(keep)


def write(out, demo, code):
    out = Path(out)
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    t = {k: [] for k in ("history_of_present_illness", "physical_examination", "laboratory_tests", "microbiology", "radiology_reports",
                         "discharge_diagnosis", "icd_diagnosis", "discharge_procedures", "icd_procedures")}
    for c in CASES.values():
        i = {"hadm_id": c["id"]}
        t["history_of_present_illness"].append({**i, "hpi": c["hpi"]})
        t["physical_examination"].append({**i, "pe": c["pe"]})
        for item, (v, lo, up) in {**NORMAL, **c["labs"]}.items():
            t["laboratory_tests"].append({**i, "itemid": item, "valuestr": v, "ref_range_lower": lo, "ref_range_upper": up})
        t["microbiology"].append({**i, "test_itemid": 90201, "valuestr": "No growth (invented).", "spec_itemid": 70012})
        for n, (mod, reg, name, text) in enumerate(c["rads"]):
            t["radiology_reports"].append({**i, "note_id": f"{c['id']}-RR-{n}", "modality": mod, "region": reg, "exam_name": name, "text": text})
        t["discharge_diagnosis"].append({**i, "discharge_diagnosis": c["dx"]})
        t["icd_diagnosis"] += [{**i, "icd_diagnosis": d} for d in c["icd"]]
        t["discharge_procedures"].append({**i, "discharge_procedure": c["proc"]})
        t["icd_procedures"] += [{**i, "icd_code": a, "icd_title": b, "icd_version": v} for a, b, v in c["codes"]]
    for name, rows in t.items():
        pd.DataFrame(rows).to_csv(out / f"{name}.csv", index=False)
    (out / "pathology_ids.json").write_text(json.dumps({p: [c["id"]] for p, c in CASES.items()}))
    lab_test_mapping(Path(demo), Path(code)).to_csv(out / "lab_test_mapping.csv", index=False)
    return out
