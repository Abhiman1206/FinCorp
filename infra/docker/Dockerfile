FROM python:3.11-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

EXPOSE 8000
CMD ["uvicorn", "fincorp_engine.main:app", "--host", "0.0.0.0", "--port", "8000", "--app-dir", "src"]
