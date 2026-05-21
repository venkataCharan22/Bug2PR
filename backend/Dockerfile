# Bug2PR backend — production Dockerfile (Render / any container host).
#
# This image deliberately does NOT install Bob CLI. Bob is for local
# developer machines only. In production we fall through to Groq/Gemini
# automatically via the LLM client chain.

FROM python:3.11-slim

# System deps: git is needed for cloning user repos, build-essential
# is needed for some Python wheels (sentence-transformers, chromadb).
RUN apt-get update && apt-get install -y --no-install-recommends \
        git \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps first so they cache when only source code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copy source
COPY . .

# Render injects $PORT at runtime. Default to 8001 for local docker runs.
ENV PORT=8001
ENV PYTHONUNBUFFERED=1

# Pre-create writable runtime dirs (Render gives us /var/lib/render-disk
# at startup; without a disk these live on the ephemeral container fs).
RUN mkdir -p uploads chroma_db

EXPOSE 8001

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1"]
