FROM ghcr.io/project-osrm/osrm-backend@sha256:729461bcc9ae9e6aafa92c0f93db9b060a32e85d5e72092c01ae4a4a9f1eb564 AS osrm
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
COPY --from=osrm /lib /opt/osrm-musl/lib
COPY --from=osrm /usr/lib /opt/osrm-musl/usr-lib
COPY --from=osrm /usr/local/bin/osrm-routed /opt/osrm-musl/osrm-routed
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RESEARCH_ENVIRONMENT=beta
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY config ./config
COPY web ./web
COPY research_dashboard ./research_dashboard
COPY bundle ./bundle
EXPOSE 8080
CMD ["python", "osrm_runtime.py"]
