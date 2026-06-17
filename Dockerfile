FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py tavern_server.py schema.sql ./

# Переменная для выбора сервера при старте контейнера
# Значение: "main" или "tavern"
ENV SERVER=main

CMD ["sh", "-c", "if [ \"$SERVER\" = 'tavern' ]; then python tavern_server.py; else python server.py; fi"]
