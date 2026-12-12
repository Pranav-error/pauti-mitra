FROM python:3.13-slim
# chromium prints the PDF pack; fonts-noto-core has Noto Sans Kannada for the Kannada text
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*
ENV CHROME=/usr/bin/chromium CHROME_ARGS="--no-sandbox --disable-dev-shm-usage" PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////data/pauti.db PAUTI_FILES=/data/files
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY engine engine
COPY server server
COPY kb kb
RUN useradd -m pauti && mkdir -p /data && chown pauti /data
USER pauti
EXPOSE 8000
CMD ["sh", "-c", "uvicorn server.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
