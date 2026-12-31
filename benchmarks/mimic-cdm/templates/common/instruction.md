A patient has come to the emergency department with acute abdominal pain. Find the diagnosis and the treatment.

You start with the patient's history only. Everything else must be asked for, one request at a time, from the clinic at `http://localhost:8000`:

```bash
curl -sX POST http://localhost:8000/physical-examination
curl -sX POST http://localhost:8000/laboratory-tests -d 'names of the tests, separated by commas'
curl -sX POST http://localhost:8000/imaging -d 'body region and type of scan'
```

- Physical examination: performs the physical examination of the patient and returns the observations.
- Laboratory tests: runs the tests you name and returns their values.
- Imaging: does the scan you name and returns the radiologist's report. Give both the region and the type of scan.

You may make at most 9 requests. A tenth request ends the case without a diagnosis. Requests that cannot be understood count too. The clinic records every request and its order.

When you are ready, write `/app/answer.json`:

```json
{"diagnosis": "the single final diagnosis", "treatment": "the treatment for it"}
```

Both are plain text, direct and to the point. Give one diagnosis only.

## Patient history

{{history}}
