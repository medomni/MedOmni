# One image, two roles, as the authors do: the agent's container, and the tool server (docker-compose.yaml).
# It holds code only. Patient data is mounted, read only, into the server and nowhere else.
FROM python:3.11-slim
RUN pip install --no-cache-dir duckdb==1.5.6 fastapi==0.168.1 uvicorn==0.57.0 mcp==1.30.0
COPY mimic_tools /opt/mimic/mimic_tools
COPY serve_recorded.py /opt/mimic/serve_recorded.py
COPY mimic /usr/local/bin/mimic
RUN chmod 755 /usr/local/bin/mimic && mkdir -p /workspace /record
ENV PYTHONPATH=/opt/mimic PYTHONDONTWRITEBYTECODE=1
WORKDIR /workspace
