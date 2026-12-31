"""How the authors name each kind of task, and our names for it."""
import hashlib

KINDS = {
    "t1_slice": "slice", "t1_wl": "window", "t1_slice_wl": "slice-window",
    "t2_slices": "count-slices", "t2_nseries": "count-series", "t2_modalities": "modalities", "t2_date": "study-date", "t2_ct_uid": "ct-uid",
    "t4_interval": "interval", "t4_slice_diff": "slice-difference", "vp_mod": "probe-modality", "vp_pre": "probe-window",
    "t3_seg": "segment-slice", "t3_find": "segment-nodule",
    "t3_oracle": "detector-slice", "t3_oracle_multi": "detector-all", "t3_oracle_vol": "detector-nodule", "t3_oracle_birads": "detector-birads",
    "t4_lesion": "new-lesion", "t4_multi": "new-lesions", "t4_birads": "birads",
}


def kind(task_id):
    return max((k for k in KINDS if task_id.startswith(k + "_")), key=len)


def case_of(task_id):
    """Their own name for the task. A probe's name holds its answer, and an agent could see it in a container's name, so it gets a code."""
    k = kind(task_id)
    return hashlib.sha256(task_id.encode()).hexdigest()[:8] if k.startswith("vp_") else task_id.removeprefix(k + "_").replace("_", "-").lower()
