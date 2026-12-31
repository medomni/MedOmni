# M4Bench

Each task asks for one clinical table over all of MIMIC-IV, such as a SOFA score for every ICU stay. By Ill et al.; [code](https://github.com/hannesill/m4).

```bash
medomni bench data connect mimic-iv --version 3.1 --path <your folder>
```

```bash
medomni bench build --set m4bench/mimic
```

You need access to MIMIC-IV 3.1, Docker and about 8 GB of disk. The first build converts the tables once.

## What differs from the authors' version

- **Tasks:** the 26 on MIMIC-IV. The 2 on eICU are not here yet.
- **Skill files:** the authors also test agents with written hints. These sets have none.
- **Helper tables:** they are separate files, so a question sees only the ones its authors allow.

The questions, the reference SQL and the scoring code are the authors' own, unchanged.

## Good to know

Many true values are 0, so a table of zeros already scores well on some tasks.
