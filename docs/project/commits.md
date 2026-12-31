# Commits

How to write one change.

## Write a commit

One commit makes one change. Name the part, then say what the commit does:

```text
pipeline: show the run in the score table
```

- Start with a verb, such as add, fix or remove.
- Keep it to 72 characters.
- Add a body only to say why.
- The only trailer is `Co-Authored-By`.

## Pick the part

| Part | Covers |
|---|---|
| `core` | The protocol and the promises. Always a commit of its own |
| `pipeline` | Building, checking, running and scoring |
| `benchmarks` | One benchmark's folder |
| `datasets` | How a dataset is read, and its policy |
| `tools` | Optional tools, such as the encoders and their gateway |
| `docs` | Docs and README |
| `repo` | Packaging, checks, release files |

Tests take the part they test.
