FROM python:3.11-slim
# The authors' versions. No data here: the database holds only views, and the tables are mounted read-only.
RUN pip install --no-cache-dir duckdb==1.4.1 pandas==2.3.1
WORKDIR /workspace
COPY database.duckdb /workspace/database.duckdb
