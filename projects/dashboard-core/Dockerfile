FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Код
COPY . .

# Данные
RUN mkdir -p /app/data /app/static /app/templates

# Tailwind CSS (если нужен)
COPY tailwind.config.js package.json postcss.config.js ./ 2>/dev/null || true

EXPOSE 80

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "80"]
