# The authors' scoring code, unchanged, from their repository at one commit.
FROM alpine@sha256:5b10f432ef3da1b8d4c7eb6c487f2f5a8f096bc91145e68878dd4a5019afde11 AS authors
ADD --checksum=sha256:0dd996944e616d315c6a00226b6bfff8071f82ce2673efd39226d828e5339fd0 https://github.com/Luab/ABRA/archive/688814615dc368a66276798cb864fe9a587d7e6c.tar.gz /repo.tar.gz
RUN mkdir /repo && tar -xzf /repo.tar.gz -C /repo --strip-components=1

FROM python:3.11-slim-bookworm@sha256:ef56ae98435cc40d8a27020b0b32a9941515acd5840f0fba34858bb34dd362d1
RUN pip install --no-cache-dir numpy==2.2.6 pyyaml==6.0.2 shapely==2.0.7
COPY --from=authors /repo/src /authors/src
ENV PYTHONPATH=/authors PYTHONDONTWRITEBYTECODE=1
COPY . /tests/
