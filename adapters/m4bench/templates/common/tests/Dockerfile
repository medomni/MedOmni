FROM python:3.11-slim
# duckdb only because the authors' lib/db.py imports it.
RUN pip install --no-cache-dir duckdb==1.4.1 pandas==2.3.1
COPY . /tests
