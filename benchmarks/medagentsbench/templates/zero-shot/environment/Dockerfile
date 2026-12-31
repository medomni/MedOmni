FROM python:3.11-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl jq tmux && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
# Harbor keeps the container alive with `sleep`, which ignores a normal stop: without this, every task ends with 10 idle seconds
STOPSIGNAL SIGKILL
CMD ["sleep", "infinity"]
