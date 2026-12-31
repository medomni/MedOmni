FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl jq tmux && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
CMD ["sleep", "infinity"]
