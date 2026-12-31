"""One question, one atom task. The video is mounted read only from the set's shared folder and never copied.

Only the questions whose video is on this machine are built, and the count is printed. The videos take 620 GB in all,
so `shared/videos` is a link to the folder the data need points at: nothing is copied, and the link holds a path from
this machine, which is the only way the protocol offers to give many tasks one large read-only folder.
"""
import argparse
import json
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
for arg in ("--data", "--out", "--cache"):
    ap.add_argument(arg, type=Path)
ap.add_argument("--set")
a = ap.parse_args()

CLONE = a.data / "medhorizon"
sys.path.insert(0, str(CLONE / "medhorizon"))
from benchmark import load_benchmark, read_jsonl  # noqa: E402

videos = (a.data / "medhorizon-videos").resolve()
(a.out / "shared/videos").parent.mkdir(parents=True, exist_ok=True)
(a.out / "shared/videos").symlink_to(videos, target_is_directory=True)

records, items = load_benchmark(CLONE / "data/medhorizon_test.jsonl")
seconds = {r["video_path"]: r["duration_seconds"] for r in records}
windows = {str(e["uid"]): e for e in read_jsonl(CLONE / "data/evidence_windows.jsonl")}
def mp4_seconds(path):
    """How long the file really is, from its own mvhd box. Returns None if it cannot be read."""
    with open(path, "rb") as f:
        end = path.stat().st_size
        stack = [(0, end)]
        while stack:
            at, stop = stack.pop()
            while at < stop - 8:
                f.seek(at)
                head = f.read(16)
                if len(head) < 8:
                    return None
                size = int.from_bytes(head[:4], "big")
                kind = head[4:8]
                if size == 1:
                    size = int.from_bytes(head[8:16], "big")
                    body = at + 16
                elif size == 0:
                    size, body = stop - at, at + 8
                else:
                    body = at + 8
                if size < 8:
                    return None
                if kind == b"mvhd":
                    f.seek(body)
                    v = f.read(20)
                    scale = int.from_bytes(v[12:16], "big")
                    length = int.from_bytes(v[16:20], "big")
                    return length / scale if scale else None
                if kind == b"moov":
                    stack.append((body, at + size))
                at += size
    return None


def whole(i):
    """Is the video here, and as long as the dataset says? Some mirrors serve a shortened copy, and a question
    whose evidence lies past the end of such a copy cannot be answered by looking."""
    p = videos / i["video_path"]
    if not p.is_file():
        return False
    got, want = mp4_seconds(p), seconds[i["video_path"]]
    # Their frame rate is 1, so a second of the annotation is a frame of the video.
    return got is not None and got >= want - 2


present = [i for i in items if (videos / i["video_path"]).is_file()]
here = sorted((i for i in present if whole(i)), key=lambda i: int(i["uid"]))
print(f"{len(here)} of {len(items)} questions have their video on this machine", file=sys.stderr)
if len(present) > len(here):
    short = sorted({i["video_path"] for i in present if not whole(i)})
    print(f"{len(present) - len(here)} more are left out: {len(short)} videos here are shorter than the dataset "
          f"says, so their evidence is not in the file ({', '.join(short)})", file=sys.stderr)

COMPOSE = """services:
  main:
    init: true
    volumes:
      - type: bind
        source: "../../../shared/videos/{video}"
        target: /data/video.mp4
        read_only: true
        bind:
          create_host_path: false
"""

with open(a.out / "cases.jsonl", "w", encoding="utf-8") as out:
    for i in here:
        case = f"q{int(i['uid']):05d}"
        out.write(json.dumps({"template": "question", "case": case,
                              "values": {"question": i["question"], "options": "\n".join(i["options"])}}, ensure_ascii=False) + "\n")
        files = a.out / "files" / f"question-{case}"
        (files / "environment").mkdir(parents=True)
        (files / "tests").mkdir()
        (files / "solution").mkdir()
        (files / "environment/docker-compose.yaml").write_text(COMPOSE.format(video=i["video_path"]))
        e = windows[i["uid"]]
        win = [[w["start"], round(w["end"] + 1 / e["fps"], 3)] for w in e["gt_frames"]]  # the end frame counts
        (files / "tests/gold.json").write_text(json.dumps({"answer": i["answer"], "windows": win,
                                                           "seconds": seconds[i["video_path"]]}, sort_keys=True))
        (files / "tests/benchmark.py").write_text((CLONE / "medhorizon/benchmark.py").read_text(encoding="utf-8"), encoding="utf-8")
        # The oracle writes the right answer only if a frame of the evidence really decodes.
        start, end = win[0] if win else (0, seconds[i["video_path"]])
        (files / "solution/solve.sh").write_text(
            f"#!/bin/bash\nset -e\nffmpeg -v error -y -ss {(start + end) / 2} -i /data/video.mp4 -frames:v 1 /tmp/look.jpg\n"
            f'[ "$(head -c 2 /tmp/look.jpg | od -An -tx1 | tr -d " ")" = ffd8 ]\necho {i["answer"]} > /answer/answer.txt\n')
        (files / "solution/wrong.sh").write_text(
            f"#!/bin/bash\necho {'ABCD'[('ABCD'.index(i['answer']) + 1) % 4]} > /answer/answer.txt\n")
        (files / "solution/broken.sh").write_text(
            "#!/bin/bash\necho 'It could be the first or the second option.' > /answer/answer.txt\n")
