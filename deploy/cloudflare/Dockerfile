FROM python:3.12-slim AS dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir --target=/packages -r requirements.txt

FROM ghcr.io/valhalla/valhalla@sha256:a2ed280ae897a701bc79af9728a62519342439007b4edf6e45a043be445ec8a2
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RESEARCH_ENVIRONMENT=beta PYTHONPATH=/packages
COPY --from=dependencies /packages /packages
COPY *.py ./
COPY config ./config
COPY routing ./routing
COPY web ./web
COPY research_dashboard ./research_dashboard
COPY bundle ./bundle
COPY tiles /data
EXPOSE 8080
ENTRYPOINT ["python3", "valhalla_runtime.py"]
CMD []
