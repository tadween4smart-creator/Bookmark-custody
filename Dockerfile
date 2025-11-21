# Use a slim Python base image
FROM python:3.11-slim

# Environment
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_ENV=production \
    PORT=5000

WORKDIR /app

# Install minimal system deps (kept small). If you need additional OS libs add them here.
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc && \
    rm -rf /var/lib/apt/lists/*

# Install Python deps (gunicorn added for production server)
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt gunicorn

# Copy app sources
COPY . .

# Create an unprivileged user and give ownership of the app directory
RUN addgroup --system flask && adduser --system --ingroup flask flask && \
    chown -R flask:flask /app

USER flask

EXPOSE 5000

# Simple healthcheck using Python's stdlib (no extra tools required)
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:5000/').getcode()==200 else 1)"

# Run with gunicorn; app:app is used because app.py defines `app = Flask(__name__)`
CMD ["gunicorn", "--workers=4", "--bind=0.0.0.0:5000", "app:app"]