FROM python:3.11-slim
RUN pip install --no-cache-dir pandas==2.2.3 numpy==2.1.3 scipy==1.14.1 scikit-learn==1.5.2
WORKDIR /workspace
COPY data /workspace/data
STOPSIGNAL SIGKILL
