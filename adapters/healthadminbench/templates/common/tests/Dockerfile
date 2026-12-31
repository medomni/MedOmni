# The authors' scoring code, unchanged, from their repository at one commit.
FROM alpine@sha256:5b10f432ef3da1b8d4c7eb6c487f2f5a8f096bc91145e68878dd4a5019afde11 AS authors
ADD --checksum=sha256:bb9991b98aa0f8f6a9a8cde736c3b7531b15bd447c74f53e952112ce4295c956 https://github.com/som-shahlab/health-admin-bench/archive/795605f2678bfdf496a5279ade46eaf8d7f43a16.tar.gz /repo.tar.gz
# their harness/__init__.py only starts the browser part, which scoring does not need
RUN mkdir /repo && tar -xzf /repo.tar.gz -C /repo --strip-components=1 && : > /repo/harness/__init__.py

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
RUN pip install --no-cache-dir jmespath==1.0.1 loguru==0.7.2 numpy==2.2.6 pillow==10.2.0 pydantic==2.10.4 pydantic-settings==2.7.1 python-dotenv==1.0.0 requests==2.31.0
COPY --from=authors /repo/harness /authors/harness
ENV PYTHONPATH=/authors PYTHONDONTWRITEBYTECODE=1
COPY . /tests/
