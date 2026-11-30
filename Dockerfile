# Playwright image ships Chromium + all system libs; version matches requirements.txt
FROM mcr.microsoft.com/playwright/python:v1.65.2-jammy

WORKDIR /app
ENV PYTHONUNBUFFERED=1 TZ=Asia/Kolkata JOBAGENT_DATA_DIR=/app/data
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Code, built-in company list and the VERSION file written by deploy.sh (see .dockerignore)
COPY . .

# Mount a persistent volume here: accounts, job history, companies.
VOLUME /app/data
EXPOSE 8000
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=8)"
CMD ["python", "-m", "jobagent", "serve"]
