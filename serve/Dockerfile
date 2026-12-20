# Debian bookworm: the glibc of trixie refuses the executable stack of CTranslate2 4.5
FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY model /model
COPY varieties.py app.py langid.py langid.json ./
ENV PORT=8080
CMD exec uvicorn app:app --host 0.0.0.0 --port $PORT
