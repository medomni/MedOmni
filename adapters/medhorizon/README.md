# MedHorizon

1,253 multiple-choice questions about long medical videos. One question is one atom task, and the video is mounted
read only from the task set's shared folder.

- **The videos are not copied.** All 340 take 620 GB, so `cases.py` links `shared/videos` to the folder the data need
  points at. The link holds a path from this machine. It is the only way the protocol offers to give many tasks one
  large read-only folder, and it means the built set is not movable between machines.
- **Only what is here is built.** `cases.py` prints how many of the 1,253 questions have their video, and builds those.
- **The agent cuts its own frames.** The authors' own runner feeds a fixed set of sampled frames to a vision model,
  which an agent cannot reproduce: here the whole video is mounted and the agent uses `ffmpeg`. The questions, options
  and answer parser are the authors' own, the sampling is not.
- **Their evidence windows are built in but unused.** `tests/gold.json` carries them, because the paper reports whether
  a model looked at the frames that hold the answer. Measuring that needs a record of what the agent looked at, and
  the protocol has no place to put one.
- **A shortened copy is not the video.** Some mirrors serve a time-lapse of a long case: four of the videos here hold
  a few hundred to a couple of thousand frames where the dataset says a hundred thousand. A question whose evidence
  lies past the end of such a file cannot be answered by looking at it, so `cases.py` reads each file's own length
  from its `mvhd` box and leaves those questions out, naming the videos it dropped.
