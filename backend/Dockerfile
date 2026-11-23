# SmartSplit backend: FastAPI + PaddleOCR on CPU.
# Build from the backend folder:  docker build -t smartsplit-api .
FROM python:3.11-slim

# Libraries OpenCV/Paddle need at runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Run as an unprivileged user (Hugging Face Spaces requires this, and it is safer anywhere).
# Everything below, including the downloaded models, lives in this user's home.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH

WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user app ./app

# Download the OCR models while building, so the first request isn't slow
# and the server doesn't need to fetch anything at startup.
RUN python -c "from app.services.ocr_service import get_ocr_engine; get_ocr_engine('small'); get_ocr_engine('medium')"

ENV PORT=8000
EXPOSE 8000

# Most hosts (Render, Fly, Railway, Cloud Run) pass the port in $PORT.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
