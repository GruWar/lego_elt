FROM apache/airflow:2.9.2

USER root

# 1. Instalace systémových závislostí pod ROOTEM
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    gcc \
    libnss3 \
    libnspr4 \
    libasound2 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libxfixes3 \
    libx11-6 \
    libxext6 \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

USER airflow

# 2. Instalace Python balíčků
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 3. Instalace prohlížečů (BEZ --with-deps, ty už máme z kroku 1)
RUN playwright install chromium