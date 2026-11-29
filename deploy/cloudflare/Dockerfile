FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 && rm -rf /var/lib/apt/lists/*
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
CMD ["python", "beta_server.py"]
