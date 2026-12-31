FROM python:3.11-slim-bookworm
# The versions are the authors' own; everything below them is as of 2025-12-15, the day of their release.
# Two files that the packages would fetch while starting are fetched here instead.
ENV LITELLM_LOCAL_MODEL_COST_MAP=True TIKTOKEN_CACHE_DIR=/opt/tiktoken PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir uv==0.8.17 && uv pip install --system --no-cache --exclude-newer 2025-12-15 litellm==1.75.9 pandas==2.3.2 numpy==2.3.2 \
      tiktoken==0.8.0 PyYAML==6.0.2 tqdm==4.66.5 sqlglot==26.9.0 sqlparse==0.5.3 python-dateutil==2.9.0.post0 \
 && python3 -c "import tiktoken; tiktoken.get_encoding('cl100k_base')"
COPY . /tests/
