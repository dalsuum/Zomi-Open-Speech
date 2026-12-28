FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY frontend frontend
RUN mkdir /data && chown 10001 /data
USER 10001
ENV LAB_DATA=/data PYTHONDONTWRITEBYTECODE=1
CMD ["uvicorn","backend.app:app","--host","0.0.0.0","--port","8000"]
