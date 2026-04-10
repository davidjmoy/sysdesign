FROM mcr.microsoft.com/devcontainers/python:3.12

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

EXPOSE 8000

CMD ["gunicorn", "--bind=0.0.0.0:8000", "--timeout=120", "--worker-class=gevent", "--workers=2", "--worker-connections=100", "app:app"]
