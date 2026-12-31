FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/data OPENBLAS_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-noto-core ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && groupadd -g 10001 speech && useradd --no-create-home -u 10001 -g 10001 speech \
 && install -d -m 700 -o 10001 -g 10001 /data
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY knowledge.py lexicon.py guide_relay.py wiki_refs.py culture.py server.py accounts.py staff.py retention.py audio_io.py prompts.py prompts.csv certificates.py certificate_pdf.py ./
RUN python -c "from certificate_pdf import render; assert render(dict(name='Myanmar မြန်မာ',issued=0,words=1,serial='TEST')).startswith(b'%PDF')"
COPY site ./site
COPY Zomi-Speech-Lab/frontend/index.html Zomi-Speech-Lab/frontend/app.js Zomi-Speech-Lab/frontend/style.css ./Zomi-Speech-Lab/frontend/
COPY ops/backup.py ./ops/
USER 10001:10001
EXPOSE 8000
CMD ["python","-m","uvicorn","server:app","--host","0.0.0.0","--port","8000","--workers","1","--proxy-headers","--forwarded-allow-ips","*","--no-access-log","--limit-concurrency","70"]
