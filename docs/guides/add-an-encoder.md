# Add an encoder

For a new encoder that reads an existing family. Encoder folders live in `tools/perception/encoders/` and are built into images; they are not part of the installed package.

## Before you start

- The encoder reads one existing family. Its code, weights and test data have licenses that allow you to package them.
- Test data for the family: synthetic or openly licensed, with a provenance note.

## Steps

1. Create the encoder folder:

    ```bash
    medomni dev perception new <family>/<encoder>
    ```

    It writes:

    ```text
    tools/perception/encoders/<family>/<encoder>/
    ├── adapter.py
    ├── card.yaml
    ├── Dockerfile
    ├── assets.json
    └── testdata/       empty, filled in step 4
    ```

2. Implement the adapter and pin the image:
    - `encode(sample, options)` in `adapter.py`, with expensive set-up in `load()`
    - base image, dependencies and source revision pinned in the Dockerfile
    - torch, if the encoder needs it, installed with `torch==<version>` from the CPU build index, at a version listed in `src/medomni/tools/perception/registry/torch.yaml`
    - weights and other files in `assets.json`, each with its source (a URL or a Hugging Face file) and sha256; the image build fetches and checks them
3. Write the model card: the family, outputs, options, license and source. See [Encoders](../reference/encoders.md).
4. Write the test data, its inputs and `PROVENANCE.md`:

    ```bash
    medomni dev studio testdata <family>__<encoder>
    ```

5. Record the expected responses on the test data, and open a pull request.

    ```bash
    medomni dev perception check tools/perception/encoders/<family>/<encoder> --freeze
    ```

## Check

```bash
medomni dev perception check tools/perception/encoders/<family>/<encoder>
```

It validates the model card with `medomni dev contracts check`, checks the Dockerfile's torch installs against the list, builds the image, checks the torch inside it is a listed CPU build, and runs the encoder's tests: it runs the image on the test data and compares the responses with `expected.json`. See [Check and freeze](../learn/perception/encoders.md#check-and-freeze). GPU encoders may run on a self-hosted runner.

Submit it as a [pull request](../project/pull-requests.md), or ship it in your own [plug-in package](../learn/core/plugins.md).

## Where next

- [Contribute](contribute.md): what else you can add.
- [Encoders](../learn/perception/encoders.md): how an encoder is checked, recorded and served.
- [Encoders reference](../reference/encoders.md): the model card fields.
