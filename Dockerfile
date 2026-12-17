# syntax=docker/dockerfile:1

# 1. Base image: official Python, "slim" variant (small: no compilers or docs).
FROM python:3.12-slim

# 2. Python behaves better in containers with these two flags:
#    - no .pyc files written to the image, - logs are printed immediately (not buffered).
#    WEB_DIR tells the API where the front end lives (see src/optionpricing/api.py).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    WEB_DIR=/app/web \
    PORT=8000

WORKDIR /app

# 3. Never run as root inside a container: create an unprivileged user.
RUN useradd --create-home --uid 10001 appuser

# 4. Install the project. Order matters for Docker's layer cache:
#    files that change rarely go first, so a code edit does not reinstall the dependencies.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install ".[app]"

# 5. Front end (static files served by the API).
COPY web ./web

USER appuser
EXPOSE 8000

# 6. Docker asks this every 30 s: "is the app alive?" (uses only the standard library).
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '8000'))"]

# 7. Start the server. 0.0.0.0 = listen on all interfaces (required inside a container).
#    `exec` makes uvicorn the main process so it receives stop signals properly.
#    The host platform (Render, Fly...) can override PORT.
CMD ["sh", "-c", "exec uvicorn optionpricing.api:app --host 0.0.0.0 --port ${PORT}"]
