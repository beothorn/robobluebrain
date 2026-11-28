FROM python:3.12-slim
# piper-tts is GPL-3.0.
RUN pip install --no-cache-dir faster-whisper==1.2.1 piper-tts==1.8.0
ENV FAST_MODEL=base ACCURATE_MODEL=small VOICE=pt_BR-cadu-medium MODELS_DIR=/models
WORKDIR /app
COPY brain/__init__.py brain/download.py brain/
# Readable by the unprivileged user the service runs as.
RUN python -m brain.download && chmod -R a+rX "$MODELS_DIR"
COPY brain brain
ENV HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/health', timeout=4)"]
CMD ["python", "-m", "brain.server"]
