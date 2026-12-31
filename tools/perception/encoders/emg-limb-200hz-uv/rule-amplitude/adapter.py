"""Descriptive signal amplitude features; no learned or diagnostic claims."""
from medomni.tools.perception.runtime.helpers import amplitude_features

FAMILY = "emg-limb-200hz-uv"


encode = amplitude_features  # shared with the other rule-amplitude encoders
