FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
RUN apt-get update && apt-get install -y --no-install-recommends curl jq tmux && rm -rf /var/lib/apt/lists/*
COPY abra.py /usr/local/bin/abra
RUN chmod 755 /usr/local/bin/abra
WORKDIR /workspace
CMD ["sleep", "infinity"]
