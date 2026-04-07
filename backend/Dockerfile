FROM python:3.12-slim

WORKDIR /app

# Install postgres client dependencies
RUN apt-get update \
    && apt-get install -y libpq-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Install centralized iLogger
COPY libs/iLogger /libs/iLogger
RUN pip install /libs/iLogger

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create docfiles directory
RUN mkdir -p /app/docfiles

COPY backend/ .

# Expose port
EXPOSE 8000

# Run FastAPI
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
