FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y build-essential libffi-dev libssl-dev libjpeg-dev zlib1g-dev libfreetype6-dev pkg-config && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

ENV PYTHONUNBUFFERED=1

CMD ["python", "bot.py"]
