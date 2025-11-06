# dockerfile - ОБНОВЛЕННАЯ ВЕРСИЯ

FROM python:3.11

WORKDIR /app

# Установка системных зависимостей включая redis-cli
RUN apt-get update && apt-get install -y postgresql-client redis-tools && rm -rf /var/lib/apt/lists/*

# Установка зависимостей Python
COPY requirements.txt .
RUN pip install -r requirements.txt

# Копирование проекта
COPY . .

# Создание директорий для статики и медиа
RUN mkdir -p staticfiles media

# Сборка статики
RUN python manage.py collectstatic --noinput

# Копирование скрипта ожидания
# COPY wait-for-services.sh /wait-for-services.sh
# RUN chmod +x /wait-for-services.sh

EXPOSE 8000

CMD ["/wait-for-services.sh", "db", "python", "manage.py", "runserver","--insecure", "0.0.0.0:8000"]