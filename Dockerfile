FROM python:3.13-slim
# Run as a non-root user (uid 1000) that owns /app itself, so SQLite can create priceai.db there.
# (COPY --chown only changes the copied files, not the /app directory that WORKDIR creates.)
RUN useradd -m -u 1000 user && mkdir /app && chown user:user /app
WORKDIR /app
COPY requirements.txt .
# shap (and numba, which it pulls in) adds ~80MB of RAM, too much for a 256MB free plan.
# Without it, backend/ml/explain.py uses its built-in permutation-sampling Shapley values.
RUN grep -v '^shap' requirements.txt > /tmp/requirements.txt \
 && pip install --no-cache-dir -r /tmp/requirements.txt
COPY --chown=user . .
USER user
# Fewer glibc malloc arenas = lower memory use for a single-process server
ENV MALLOC_ARENA_MAX=2 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
