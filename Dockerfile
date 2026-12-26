FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV PYTHONUNBUFFERED=1 TWIGGY_DB=/data/twiggy.sqlite PORT=8000
RUN mkdir -p /data
EXPOSE 8000
CMD ["sh","-c","uvicorn twiggy.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
