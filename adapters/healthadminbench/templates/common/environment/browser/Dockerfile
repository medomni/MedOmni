# The authors' web portals and browser harness, unchanged, from their repository at one commit.
FROM alpine@sha256:5b10f432ef3da1b8d4c7eb6c487f2f5a8f096bc91145e68878dd4a5019afde11 AS authors
ADD --checksum=sha256:bb9991b98aa0f8f6a9a8cde736c3b7531b15bd447c74f53e952112ce4295c956 https://github.com/som-shahlab/health-admin-bench/archive/795605f2678bfdf496a5279ade46eaf8d7f43a16.tar.gz /repo.tar.gz
RUN mkdir /repo && tar -xzf /repo.tar.gz -C /repo --strip-components=1

FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS portals
COPY --from=authors /repo/benchmark/v3/portals /portals
WORKDIR /portals
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm ci --no-audit --no-fund && npm run build && rm -rf .next/cache

FROM mcr.microsoft.com/playwright/python:v1.48.0-jammy@sha256:6bbd515848db4042068571135979b6ee6d330a794b28e037e3a6ccd7f2abfa26
RUN pip install --no-cache-dir jmespath==1.0.1 loguru==0.7.2 numpy==2.2.6 pillow==10.2.0 playwright==1.48.0 pydantic==2.10.4 pydantic-settings==2.7.1 python-dotenv==1.0.0 requests==2.31.0
COPY --from=portals /usr/local/bin/node /usr/local/bin/node
COPY --from=portals /portals /portals
COPY --from=authors /repo/harness /authors/harness
COPY serve.py /serve.py
ENV PYTHONPATH=/authors NEXT_TELEMETRY_DISABLED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python3", "-u", "/serve.py"]
