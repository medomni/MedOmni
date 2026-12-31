"""VitalDB's download list, on its own case ids and on a dummy copy's."""
from medomni.pipeline.loading import find_package, hooks


def test_vitaldb_lists_dummy_and_real_cases():
    mod = hooks.module(find_package("vitaldb"), "download", derives=False)
    for ids in (["DUMMY-10", "DUMMY-2"], ["10", "2"]):
        assert [f[1] for f in mod.files(None, {}, dict.fromkeys(ids, {}))] == [f"cases/{ids[1]}.vital", f"cases/{ids[0]}.vital"]
