"""The checks: how MedOmni looks whether a recipe keeps its two promises.

    privacy.py    the five rules of privacy
    parity.py     the three rules of parity
    policy.py     policy.yaml: what a dataset's licence allows, which the privacy checks read

The Core names the rules and holds the fingerprint (core/promises.py). The checks here fill the rules' slots. A better
check, or one for a new kind of data, is added here, and the Core does not change. construct/check.py and
construct/task_set.py run them for every benchmark in the same way.
"""
