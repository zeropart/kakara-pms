# Kakara VHP PMS — FastAPI + SQLite. One image for the app, the Medex loader and the backup job.
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 TZ=Asia/Dhaka
WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY app app
COPY scripts scripts
COPY static static
COPY mockup/drugs.json mockup/drugs.json
ARG RELEASE=dev
RUN sed -i "s/__V__/${RELEASE}/g" static/*.html && echo "${RELEASE}" > /srv/RELEASE
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health',timeout=4).status==200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-server-header", "--workers", "1"]

FROM base AS test
COPY requirements-dev.txt .
RUN pip install -r requirements-dev.txt
COPY tests tests
CMD ["pytest", "-q", "tests/api"]
