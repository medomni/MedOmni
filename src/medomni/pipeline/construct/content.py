"""Studio's content kinds (R-145): the v1 builder's dataset packages, with their templates and cohorts (R-144)."""
from medomni.pipeline.contracts import DataPackage, DatasetPolicy
from medomni.pipeline.construct.build.contracts import (Cohort, CohortTests, EvidenceRules, LabelLibrary,
                                                        TaskTemplate, V1DatasetConfig)
from medomni.pipeline.construct.build.where import QUESTIONS
from medomni.pipeline.plugins import Files, Kind

CONTENT = (
    Kind("datasets", "datasets/*/dataset.yaml", 1),
    Kind("tasks", "datasets/*/tasks/*/template.yaml", 1),
    Kind("tasks", f"{QUESTIONS}/*/tasks/*/template.yaml", 1),
    # Either shape: a package that says how MedOmni reads the data, or one for data its benchmark reads itself.
    Files("dataset config", "datasets", "datasets/*/dataset.yaml", V1DatasetConfig | DataPackage),
    Files("dataset policy", "policies", "datasets/*/policy.yaml", DatasetPolicy),
    *(files for home in ("datasets", QUESTIONS) for files in (  # a package's own questions, and MedOmni-Bench's
        Files("recipe", "recipes", f"{home}/*/labels.yaml", LabelLibrary),
        Files("recipe", "recipes", f"{home}/*/evidence.yaml", EvidenceRules),
        Files("task template", "templates", f"{home}/*/tasks/*/template.yaml", TaskTemplate),
        Files("recipe", "recipes", f"{home}/*/tasks/*/cohorts/*.tests.yaml", CohortTests),
        Files("recipe", "recipes", f"{home}/*/tasks/*/cohorts/*.yaml", Cohort, exclude=("*.tests.yaml",)))),
)
