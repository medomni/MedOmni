# It holds the same server file, byte for byte, as the authors' image. The authors start it with no Java options.
FROM alienkevin/medagentbench-harbor@sha256:34f39c0b68c837af39b8e7008bf0d6ab6f862c9595ff24c317db8170d7154b69
ENV JAVA_TOOL_OPTIONS= PYTHONPATH=/app/authors PYTHONDONTWRITEBYTECODE=1
COPY --chmod=755 apptainer /usr/local/bin/apptainer
COPY authors /app/authors
COPY serve.py /serve.py
STOPSIGNAL SIGKILL
CMD ["python3", "-u", "/serve.py"]
