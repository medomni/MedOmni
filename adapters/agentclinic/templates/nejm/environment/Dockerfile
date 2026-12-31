FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends curl jq tmux && rm -rf /var/lib/apt/lists/*
WORKDIR /workspace
COPY image.jpg /workspace/image.jpg
CMD ["sleep", "infinity"]
