"""A rule encoder: the mean heart rate. No model and no weights."""
import numpy as np

from medomni.tools.perception.runtime import Degraded, labels

FAMILY = "wearable-hr-1min-bpm"


def encode(sample, options):
    """A decoded recording in, a list of output blocks out. Raise Degraded for input you cannot use."""
    x = np.asarray(sample["values"], dtype=float)
    x = x[np.isfinite(x) & (x > 0)]
    if not x.size:
        raise Degraded("no valid heart-rate readings")
    return [labels([dict(label="heart_rate_mean", value=float(x.mean()), unit="bpm"),
                    dict(label="valid_count", value=int(x.size), unit="1")], "physical")]
