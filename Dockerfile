FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

# CPU-only torch keeps the image smaller (~2.5 GB instead of ~7 GB with CUDA)
RUN pip install --index-url https://download.pytorch.org/whl/cpu torch
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY sentra ./sentra
COPY api ./api
COPY app ./app
COPY config ./config
# trained artifacts (run `python -m sentra.train` before building)
COPY models ./models
COPY results ./results

EXPOSE 8000 8501
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
