"""The Core: what every part of MedOmni stands on.

    protocol.py    the form of a recipe: what a benchmark is
    promises.py    the two promises of a recipe, privacy and parity: the eight rules by name, and the fingerprint

The Core is small and protected. Every other part cites it, and none keeps a copy of its own. So a foundation can only
change here, where a person sees the whole change, and not by accident inside a feature.

Two rules keep it so, and both are checked:

1. The Core knows nothing else. It imports Python, pydantic and itself. If something here needs a dataset reader, Harbor
   or a container, it belongs in the Pipeline.
2. A change to the Core comes alone, and the owner of MedOmni approves it.

The Core is thin on purpose. It says what a recipe is and what is promised, and never how to look: a check is in the
Pipeline (pipeline/checks), so that a better one can replace it without a change here.

Before you add something, ask: must every part follow this? If one benchmark needs it, it goes in that benchmark. If
many benchmarks use it but could do without it, it goes in the Pipeline.
"""
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints


class Contract(BaseModel):
    """A record that two parts agree on. An unknown field is an error, because it is usually a spelling mistake, and a
    spelling mistake in a safety rule must not pass in silence. Nobody can change a record after it is read."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, populate_by_name=True)


NonEmpty = Annotated[str, StringConstraints(min_length=1)]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9-]*$")]
Version = Annotated[str, StringConstraints(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")]
def _inside(path: str) -> str:
    if not path or path.startswith("/") or ".." in path.split("/") or "\\" in path:
        raise ValueError("a path inside its folder: not absolute, and without ..")
    return path


#: a path that stays inside its folder
Inside = Annotated[str, AfterValidator(_inside)]
Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
