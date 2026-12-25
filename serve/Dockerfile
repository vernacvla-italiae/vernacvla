# Debian bookworm: the glibc of trixie refuses the executable stack of CTranslate2 4.5
FROM python:3.11-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt huggingface_hub==0.26.5
# the model, from the ct2-int8 folder of the Hugging Face repository at a fixed revision
RUN python -c "from huggingface_hub import snapshot_download; snapshot_download('vernacvla-italiae/nllb-200-3.3B-varieties-of-italy', revision='eab8fe4fdc15114c84feced56e8fb9573e85ca94', allow_patterns=['ct2-int8/*'], local_dir='/tmp/hf')" \
 && mv /tmp/hf/ct2-int8 /model && rm -rf /tmp/hf /root/.cache
COPY varieties.py hints.py app.py langid.py langid.json ./
ENV PORT=8080
CMD exec uvicorn app:app --host 0.0.0.0 --port $PORT
