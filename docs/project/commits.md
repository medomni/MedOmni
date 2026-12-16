# Commits

How to write one change.

## Write a commit

One commit makes one change. Name the part, then say what the commit does:

```text
bench: show the run in the score table
```

- Start with a verb, such as add, fix or remove.
- Keep it to 72 characters.
- Add a body only to say why.
- The only trailer is `Co-Authored-By`.

## Pick the part

| Part | Covers |
|---|---|
| `core` | Contracts, commands, loading, cache |
| `bench` | Running and scoring |
| `perception` | Encoders and the gateway |
| `studio` | Datasets and tasks |
| `docs` | Docs and README |
| `repo` | Packaging, checks, release files |

Tests take the part they test.
