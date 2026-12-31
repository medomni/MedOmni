"""MedOmni: open-source software for medical AI on many data modalities."""
from importlib.metadata import PackageNotFoundError, version as _version

try:
    __version__ = _version("medomni")
except PackageNotFoundError:  # running from a source tree that was never installed
    __version__ = "0.0.0+unknown"


# ---- old names ----
# Until 0.4, the shared code was in `medomni.core`, and Bench, Studio and Perception were packages beside it. The shared
# code, Bench and Studio are the Pipeline now, Perception is one of the Tools, and the Core holds only the protocol and the
# promises. Plug-in packages written for 0.3 still import the old names, so each old name gives the very same module as
# the new one. `python -m` works with an old name too.
import importlib as _importlib
import importlib.abc as _abc
import importlib.util as _util
import sys as _sys

_MOVED = {f"medomni.core.{part}": f"medomni.pipeline.{part}" for part in (
    "builders", "cache", "cli", "contracts", "families", "hashing", "loading", "plugins", "tasks", "testing", "workspace")} | {
    "medomni.bench": "medomni.pipeline.evaluate",
    "medomni.studio": "medomni.pipeline.construct",
    "medomni.perception": "medomni.tools.perception"}


def _new_name(name: str) -> str | None:
    """The name a module has now, or None when it has not moved."""
    for old, new in _MOVED.items():
        if name == old or name.startswith(old + "."):
            return new + name[len(old):]
    return None


class _OldNames(_abc.MetaPathFinder, _abc.InspectLoader):
    def find_spec(self, name, path=None, target=None):
        new = _new_name(name)
        found = _util.find_spec(new) if new else None
        if found is None:
            return None
        spec = _util.spec_from_loader(name, self, origin=found.origin, is_package=found.submodule_search_locations is not None)
        spec.submodule_search_locations = found.submodule_search_locations
        return spec

    def create_module(self, spec):
        module = _importlib.import_module(_new_name(spec.name))
        self._own = module.__spec__  # the import system is about to write the old name over it
        return module

    def exec_module(self, module):
        module.__spec__ = self._own
        # The parts it has already loaded get their old names now. Were they imported by an old name later, Python would
        # write the module over a function of the same name in its parent, such as `loading.options`.
        for old, new in _MOVED.items():
            for name, part in list(_sys.modules.items()):
                if name.startswith(module.__name__ + ".") and name.startswith(new + "."):
                    _sys.modules.setdefault(old + name[len(new):], part)

    def get_code(self, name):  # what `python -m` runs
        return _util.find_spec(_new_name(name)).loader.get_code(_new_name(name))

    def get_source(self, name):
        return _util.find_spec(_new_name(name)).loader.get_source(_new_name(name))


_sys.meta_path.insert(0, _OldNames())
