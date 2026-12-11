FROM python:3.12-slim

WORKDIR /app

COPY nop_core ./nop_core
COPY demo.py ./demo.py
COPY README.md ./README.md
COPY LICENSE ./LICENSE

RUN mkdir -p /data

ENV PYTHONUNBUFFERED=1
ENV NOP_HOST=0.0.0.0
ENV PORT=8787
ENV NOP_DATA_DIR=/data

EXPOSE 8787

CMD ["python3", "-m", "nop_core.server"]
