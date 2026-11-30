FROM python:3.13-slim
# Hugging Face Spaces runs the container as user 1000; give it ownership of /app
# so SQLite (priceai.db) can be written. Works the same on other hosts.
RUN useradd -m -u 1000 user
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=user . .
USER user
EXPOSE 8000
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
