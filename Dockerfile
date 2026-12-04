FROM python:3.13.9-slim
WORKDIR /app
COPY requirements-u2.txt requirements-u3.txt ./
RUN pip install --no-cache-dir -r requirements-u3.txt && useradd --create-home --uid 10001 app
COPY --chown=app:app . .
USER app
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
