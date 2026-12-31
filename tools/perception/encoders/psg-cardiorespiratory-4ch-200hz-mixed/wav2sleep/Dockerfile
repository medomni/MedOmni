FROM python:3.11-slim@sha256:1042b61448fef4ba92d16a8c7eb4996d027568ce64792a7877fd88511e0af7c6
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.7.1
RUN pip install --no-cache-dir pyyaml==6.0.2 numpy==2.3.1 scipy==1.16.1 edfio==0.4.16 hydra-core==1.3.2 omegaconf==2.3.0 pandas==2.3.2 pyarrow==21.0.0 pyedflib==0.1.42 huggingface-hub==0.34.4 numba==0.62.1 "setuptools<81"
WORKDIR /app
COPY src/medomni/tools/perception/runtime/assets.py tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/assets.json ./
COPY tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/assets ./assets
RUN python assets.py --verify-only && pip install --no-deps ./assets/source

# The runtime (R-117) and the Core modules it uses (families, contracts, R-120), under /app/medomni.
RUN pip install --no-cache-dir pydantic==2.14.2
COPY src/medomni/__init__.py medomni/
COPY src/medomni/pipeline medomni/pipeline
COPY src/medomni/tools/__init__.py medomni/tools/
COPY src/medomni/tools/perception/__init__.py medomni/tools/perception/
COPY src/medomni/tools/perception/runtime medomni/tools/perception/runtime
COPY datasets/families datasets/families
# The encoder: its adapter, card and test data (test data travels with the image).
COPY tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/adapter.py tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/card.yaml ./
COPY tools/perception/encoders/psg-cardiorespiratory-4ch-200hz-mixed/wav2sleep/testdata ./testdata
ENV PYTHONPATH=/app MEDOMNI_ROOT=/app APP_DIR=/app DATA_ROOT=/data PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2
EXPOSE 8080
CMD ["python", "-m", "medomni.tools.perception.runtime.serve", "serve"]
