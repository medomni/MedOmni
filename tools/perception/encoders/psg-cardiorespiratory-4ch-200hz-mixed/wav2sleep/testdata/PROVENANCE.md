# Test-data provenance

`input.edf` is generated: 300 seconds of ECG, pleth and the abdominal and thoracic belts at 200 Hz, all from one subject, from MedOmni's dummy-data generator at the physiology level. It holds no recorded data.

Regenerate it from the repository root:

```bash
uv run python -c "from medomni.pipeline import families; from medomni.pipeline.families.dummy import make_dummy; make_dummy(families.get('psg-cardiorespiratory-4ch-200hz-mixed'), seed=2026, out_dir='tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/testdata', name='input', subject='DUMMY-1')"
```

- Generator: `medomni.pipeline.families.dummy`, MedOmni 0.3.0.dev0, seed 2026, subject `DUMMY-1`.
- License: the repository's license.
- `expected.json` is the encoder image's response to this file (Stage 3, T2); v0.2.1's image gives the same response.
