FROM python:3.12-slim
WORKDIR /workspace
# Harbor keeps the container alive with a process that ignores the stop signal; without this line each stop waits 10 s.
STOPSIGNAL SIGKILL
