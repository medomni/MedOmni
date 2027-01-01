# M4Bench

**Planned. This folder holds its place, and there is no benchmark in it yet.**

Each task asks for one clinical table over all of MIMIC-IV, such as a SOFA score for every ICU stay. By Ill et al.; [code](https://github.com/hannesill/m4).

## What is missing

- **The same tasks on every machine.** Two builds from the same data give table files that are not byte for byte the same, so MedOmni cannot yet confirm that two labs have the same tasks.
- **No way out to the internet.** The containers of its tasks do not yet say that their network is closed.

An earlier conversion, without these two checks, is in [`adapters/m4bench`](../../adapters/m4bench/README.md).
