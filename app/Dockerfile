# Build from the repo root: docker build -f app/Dockerfile -t unbot-app .
FROM python:3.12-slim
WORKDIR /srv
COPY skills/unbot/scripts/unbot.py skills/unbot/scripts/unbot.py
COPY app/unbot_app.py app/unbot_app.py
ENV PORT=3000 PYTHONUNBUFFERED=1
EXPOSE 3000
USER nobody
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/healthz' % os.environ.get('PORT','3000'))"
CMD ["python", "app/unbot_app.py"]
