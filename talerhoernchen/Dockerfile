# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
COPY static ./static
COPY templates ./templates
CMD ["python", "app.py"]

# Secret contents do not invalidate cached layers. CI always rebuilds this stage.
FROM app AS registered
RUN --mount=type=secret,id=fints_product_id,required=true python product.py

# Default builds never inherit the registered stage, even with a warm cache.
FROM app AS standalone
