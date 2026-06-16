FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy and install Python dependencies first (layer cache optimization)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy extraction script
COPY main.py .

# Run as non-root user for security
RUN useradd -m -u 1000 extractor
USER extractor

# Entrypoint
CMD ["python", "main.py"]
