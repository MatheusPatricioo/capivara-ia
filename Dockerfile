# The HTTP API over the RAG (docs/api.md, docs/deploy.md): only the brain's code and
# prompts, without the 3D world, the studio or the voice extras.
FROM python:3.12-slim

# Log lines reach `docker logs` at once; no .pyc files written inside the container.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# The base image can be weeks behind the security fixes of Debian.
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

# Dependencies first, in their own layer: a code change does not reinstall them.
COPY pyproject.toml ./
RUN pip install --no-cache-dir .

COPY brain/src brain/src
COPY brain/prompts brain/prompts

RUN useradd --create-home --shell /usr/sbin/nologin capybara
USER capybara

WORKDIR /app/brain
# Inside a container the API must listen on every interface, or the published port
# reaches nothing. Who can reach it is decided by the port mapping in compose.yaml.
ENV API_HOST=0.0.0.0 \
    API_PORT=8000
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["python", "-m", "src.capybara_api"]
