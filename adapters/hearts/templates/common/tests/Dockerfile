FROM python:3.11-slim-bookworm
# The authors' versions, from their uv.lock.
RUN pip install --no-cache-dir numpy==2.3.5 pandas==2.3.3 scipy==1.16.3 json-repair==0.54.2 loguru==0.7.3 typing-extensions==4.15.0
COPY . /tests
