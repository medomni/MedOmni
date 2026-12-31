"""A right and a plausible wrong way through each task: the authors' reference steps, with arguments from their answer key."""
import math

LUNG = {"window_width": 1500, "window_center": -600}


def circle(points):
    """The circle with a polygon's centre and area: the best circle in the authors' scoring."""
    pairs = list(zip(points, points[1:] + points[:1]))
    cross = [p[0] * q[1] - q[0] * p[1] for p, q in pairs]
    area = sum(cross) / 2
    centre = [sum((p[i] + q[i]) * c for (p, q), c in zip(pairs, cross)) / (6 * area) for i in (0, 1)]
    return {"center": centre, "radius": math.sqrt(abs(area) / math.pi)}


def marks(task):
    """Every outline the task asks for: its name, slice and points."""
    key = task["expected_outcome"]
    if "reference_findings" in key:
        return [(f["label"], int(s), p) for f in key["reference_findings"] for s, p in f["reference_polygons"].items()]
    if "reference_polygons" in key:
        return [("Nodule", int(s), p) for s, p in sorted(key["reference_polygons"].items(), key=lambda x: int(x[0]))]
    return [("Nodule", key["slice_index"], key["reference_polygon"])] if "reference_polygon" in key else []


def report(key):
    said = {k: key[k] for k in ("laterality", "lesion_count", "birads_category", "enhancement_present")}
    return said | ({"findings": [{"location_quadrant": key["lesion_quadrant"]}]} if key.get("lesion_quadrant") else {})


def steps(task, series):
    """The reference trajectory, one tool after another."""
    key, study, base = task["expected_outcome"], task["study_uid"], task.get("baseline_study_uid")
    loaded = task.get("initial_series_uid")
    count = {s["series"]: s["files"] for s in series}
    of_study = {s["series"]: s["study"] for s in series}
    todo, lesions = marks(task), list(key.get("reference_lesions") or ([key] if "reference_point" in key else []))
    pick = [task.get("baseline_series_uid"), task.get("followup_series_uid")] if lesions else [
        s["series"] for s in series if s["modality"] == "MR" and s["series"] != loaded] + [loaded]
    asks, overview, at = [base, study] if base and "answer" in key else [study], False, 0
    for tool in task["reference_trajectory"]:
        if tool in ("get_study_series", "get_study_metadata"):
            args = {"study_uid": asks.pop(0)}
        elif tool == "select_series":
            loaded = pick.pop(0)
            args = {"series_uid": loaded}
        elif tool == "set_viewport_slice":
            at = key["slice_index"] if task["task_type"] == "viewer_control" else todo[0][1] if todo else lesions[0]["slice_index"] if lesions else count[loaded] // 2
            at = min(at, count[loaded] - 1)
            args = {"slice_index": at}
        elif tool == "set_window_level":
            args = {k: key[k] for k in ("window_width", "window_center")} if "window_width" in key else LUNG
        elif tool == "get_dicom_image":
            args = {"study_uid": of_study[loaded], "series_uid": loaded, "slice_index": at}
        elif tool in ("query_pathology_model", "query_birads_model"):
            args = {"series_uid": loaded} | ({"slice_index": todo[0][1]} if overview else {})
            overview = True
        elif tool in ("add_circle_segmentation", "add_polygon_segmentation"):
            label, at, points = todo.pop(0)
            args = {"label": label, "slice_index": at} | (circle(points) if "circle" in tool else {"points": points})
        elif tool == "submit_answer":
            args = {"answer": key["answer"]}
        elif tool == "submit_longitudinal_finding":
            lesion = lesions.pop(0)
            args = {"finding_type": "new_lesion", "slice_index": lesion["slice_index"], "location": lesion["reference_point"]}
        elif tool == "submit_longitudinal_complete":
            args = {}
        elif tool == "submit_birads_report":
            args = report(key)
        else:
            raise SystemExit(f"abra: no right step for {tool}")
        yield tool, args
    if todo or lesions:
        raise SystemExit(f"abra: {task['id']} has marks its reference steps do not make")


def turns(calls, limit):
    """One tool a turn. What is over the task's limit goes into the last turn, as a model may use several tools at once."""
    calls = list(calls)
    head, tail = calls[:limit - 1], calls[limit - 1:]
    return [[tool, args] for tool, args in head] + ([[x for call in tail for x in call]] if tail else [])


def right(task, series):
    return turns(steps(task, series), task["max_turns"])


def wrong(task, series):
    """The same steps, with another answer in every one that counts."""
    def other(tool, args):
        key, args = task["expected_outcome"], dict(args)
        if task["task_type"] == "viewer_control" and tool == "set_viewport_slice":
            args["slice_index"] = 1 if args["slice_index"] != 1 else 2
        elif task["task_type"] == "viewer_control" and tool == "set_window_level":
            args = {"window_width": args["window_width"] + 300, "window_center": args["window_center"] + 100}
        elif tool == "submit_answer":
            said = key["answer"]
            args["answer"] = "ABCD"[("ABCD".index(said) + 1) % 4] if said in tuple("ABCD") else str(int(said) + 3) if said.lstrip("-").isdigit() else "unknown"
        elif tool == "add_circle_segmentation":
            args["center"] = [c + 150 for c in args["center"]]
        elif tool == "add_polygon_segmentation":
            args["points"] = [[c + 150 for c in p] for p in args["points"]]
        elif tool == "submit_longitudinal_finding":
            args["location"] = {k: v + 150 for k, v in args["location"].items()}
        elif tool == "submit_birads_report":
            args = {"laterality": "left" if key["laterality"] != "left" else "right", "lesion_count": key["lesion_count"] + 3,
                    "birads_category": 1, "enhancement_present": not key["enhancement_present"]}
        return tool, args
    return turns((other(*c) for c in steps(task, series)), task["max_turns"])
