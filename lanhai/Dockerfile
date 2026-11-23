FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LANHAI_HOST=0.0.0.0 \
    LANHAI_PORT=8776

WORKDIR /app
COPY lanhai ./lanhai
RUN mkdir -p /app/lanhai/var && chown -R 10001:10001 /app/lanhai/var
USER 10001:10001

EXPOSE 8776
HEALTHCHECK --interval=20s --timeout=5s --start-period=8s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8776/api/health', timeout=3)"

CMD ["python", "-m", "lanhai.server", "--host", "0.0.0.0", "--port", "8776"]
