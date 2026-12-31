# The grader: the authors' evaluator plus its PubMedBERT text matcher, on CPU, with the weights baked in.
FROM python:3.11-slim
ENV PIP_NO_CACHE_DIR=1 HF_HUB_DISABLE_TELEMETRY=1 PYTHONDONTWRITEBYTECODE=1
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
RUN pip install numpy==2.2.6 pandas==2.3.3 pyarrow==21.0.0 transformers==4.57.1 sentence-transformers==5.1.2
RUN python -c "from huggingface_hub import snapshot_download as d; d('NeuML/pubmedbert-base-embeddings', revision='b79526d6ef3645e0df4530322e266f24c829f5ef', local_dir='/opt/pubmedbert', ignore_patterns=['*.bin', '*.csv'])"
# Without the thread limit PyTorch starts one thread per host core inside a 2-core quota: 21 s instead of 2.5 s.
ENV HF_HUB_OFFLINE=1 OMP_NUM_THREADS=2
COPY . /tests
