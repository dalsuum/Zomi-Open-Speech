FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-runtime
WORKDIR /srv
RUN python -m pip install --no-cache-dir "numpy>=1.26,<3" "transformers==4.57.1" "runpod>=1.7,<2"
COPY recognizer.py runpod_worker.py ./
CMD ["python","-u","runpod_worker.py"]
