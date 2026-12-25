FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd -g 10001 speech && useradd --no-create-home -u 10001 -g 10001 speech \
 && install -d -m 700 -o 10001 -g 10001 /data
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY server.py accounts.py audio_io.py prompts.py prompts.csv ./
COPY site ./site
COPY ops/backup.py ./ops/
USER 10001:10001
EXPOSE 8000
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8000","--workers","1","--proxy-headers","--forwarded-allow-ips","*","--no-access-log","--limit-concurrency","70"]
