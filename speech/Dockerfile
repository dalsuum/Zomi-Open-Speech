FROM python:3.12-slim
ENV HF_HOME=/cache HF_HUB_DISABLE_TELEMETRY=1 PYTHONUNBUFFERED=1 OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
WORKDIR /service
RUN groupadd -g 10002 zomiworker && useradd -u 10002 -g zomiworker -m zomiworker && mkdir /cache && chown zomiworker:zomiworker /cache
COPY requirements.txt .
RUN pip install --no-cache-dir torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu && pip install --no-cache-dir -r requirements.txt
COPY worker.py .
USER zomiworker
CMD ["python","-m","uvicorn","worker:app","--host","0.0.0.0","--port","8100","--no-access-log","--workers","1","--limit-concurrency","8"]
