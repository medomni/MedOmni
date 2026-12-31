"""Stand-in: the clinic matches test names and scans, which needs no language model. Using one here is an error."""
class _NoModel:
    def add_pipe(self, *a, **k): ...
    def __call__(self, *a, **k): raise RuntimeError("the clinic has no language model")
def load(*a, **k): return _NoModel()
