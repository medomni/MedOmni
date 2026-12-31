FROM python:3.11-slim
COPY server.py stay.json /app/
RUN mkdir -p /record && touch /record/calls.jsonl
CMD ["python3", "-u", "/app/server.py"]
