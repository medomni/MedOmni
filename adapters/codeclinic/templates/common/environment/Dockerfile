FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends tmux && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir duckdb==1.5.1 pandas==2.3.1 numpy==2.2.6
COPY run_python /usr/local/bin/run_python
RUN chmod 755 /usr/local/bin/run_python
WORKDIR /workspace
CMD ["sleep", "infinity"]
