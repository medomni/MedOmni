# Build context: the repository root (docker build -f tools/perception/encoders/eeg-sleep-6ch-200hz-uv/yasa/Dockerfile .)
FROM python:3.11-slim@sha256:1042b61448fef4ba92d16a8c7eb4996d027568ce64792a7877fd88511e0af7c6
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir pyyaml==6.0.2 edfio==0.4.16 yasa==0.7.0 numpy==2.2.6 pandas==2.2.3 scipy==1.15.3 mne==1.10.2 lightgbm==4.6.0 scikit-learn==1.6.1
WORKDIR /app

# The runtime (R-117) and the Core modules it uses (families, contracts, R-120), under /app/medomni.
RUN pip install --no-cache-dir pydantic==2.14.2
COPY src/medomni/__init__.py medomni/
COPY src/medomni/pipeline medomni/pipeline
COPY src/medomni/tools/__init__.py medomni/tools/
COPY src/medomni/tools/perception/__init__.py medomni/tools/perception/
COPY src/medomni/tools/perception/runtime medomni/tools/perception/runtime
COPY datasets/families datasets/families
# The encoder: its adapter, card and test data (test data travels with the image).
COPY tools/perception/encoders/eeg-sleep-6ch-200hz-uv/yasa/adapter.py tools/perception/encoders/eeg-sleep-6ch-200hz-uv/yasa/card.yaml ./
COPY tools/perception/encoders/eeg-sleep-6ch-200hz-uv/yasa/testdata ./testdata
ENV PYTHONPATH=/app MEDOMNI_ROOT=/app APP_DIR=/app DATA_ROOT=/data PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["python", "-m", "medomni.tools.perception.runtime.serve", "serve"]
