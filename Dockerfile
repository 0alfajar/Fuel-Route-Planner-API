FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CACHE_DIR=/app/.cache

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Build a ready-to-run database with public places and synthetic demo stations.
RUN DJANGO_DEBUG=false DJANGO_SECRET_KEY=build-only python manage.py collectstatic --noinput \
    && python manage.py migrate --noinput \
    && python manage.py import_places \
    && python manage.py import_fuel_stations --path data/fuel_prices.example.csv

RUN useradd --create-home appuser && mkdir -p "$CACHE_DIR" && chown -R appuser /app
USER appuser

EXPOSE 8000

# --preload loads Django, numpy and scipy once, before workers fork.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--preload", "--access-logfile", "-"]
