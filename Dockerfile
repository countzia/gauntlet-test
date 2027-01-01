FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin gauntlet \
    && chown -R gauntlet:gauntlet /app

USER gauntlet

ENTRYPOINT ["gauntlet"]
CMD ["--help"]
