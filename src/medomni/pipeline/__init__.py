"""MedOmni Pipeline: the path every benchmark takes. `construct` builds the tasks, `evaluate` runs and scores them, and the
other folders hold what both share.

The shared folders import neither stage. Modules here import heavy libraries (pandas, pyarrow) inside functions, so that
`medomni --help` and `import medomni.pipeline` stay fast.
"""
