FROM node:24-alpine AS assets

WORKDIR /app

COPY package.json package-lock.json ./

RUN npm ci

COPY esignature ./esignature

RUN npm run build

FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./

RUN pip install --no-cache-dir -r requirements.txt

COPY manage.py ./
COPY config ./config
COPY esignature ./esignature
COPY LICENSE README.md ./
COPY --from=assets /app/esignature/static/tailwind.css ./esignature/static/tailwind.css

RUN SECRET_KEY=build python manage.py collectstatic --noinput

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi --bind 0.0.0.0:8000"]
