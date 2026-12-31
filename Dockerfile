# GB Tourism Chatbot — Docker recipe
# Build:  docker build -t gb-tourism .
# Run:    docker run -p 8501:8501 -e GROQ_API_KEY=your_key_here gb-tourism
# Then open http://localhost:8501 in the browser.

# 1) Base image: small Linux with Python 3.11 already installed
FROM python:3.11-slim

# 2) Settings: clean Python output, no .pyc files, Streamlit on port 8501
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true

# 3) Working folder inside the container
WORKDIR /app

# 4) Install libraries first (this layer is cached, so rebuilds stay fast
#    when only the app code changes)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 5) Copy the app code + FAISS index + metadata into the container
#    (.dockerignore keeps out files the running app does not need)
COPY . .

# 6) The chatbot listens on port 8501
EXPOSE 8501

# 7) Health check: is Streamlit answering?
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')" || exit 1

# 8) Start the chatbot when the container runs
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
