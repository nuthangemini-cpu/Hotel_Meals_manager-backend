FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p /app/media /app/staticfiles \
    && DJANGO_SECRET_KEY=build-only-temp-key-not-used-in-runtime-1234567890 \
       DJANGO_SETTINGS_MODULE=config.settings.base \
       DB_ENGINE=sqlite \
       python manage.py collectstatic --noinput

RUN addgroup --system appgroup && adduser --system --home /app --ingroup appgroup appuser \
    && chown -R appuser:appgroup /app
ENV HOME=/app
USER appuser

EXPOSE 8000

CMD ["sh", "-c", "gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3 --timeout 60 --no-control-socket --access-logfile - --error-logfile -"]
