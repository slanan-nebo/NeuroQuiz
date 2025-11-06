import time
import sys
import os
import subprocess


def check_postgres():
    """Проверка доступности PostgreSQL"""
    for i in range(30):
        try:
            result = subprocess.run([
                'pg_isready', '-h', 'db', '-U', os.getenv('DB_USER', 'neuroquiz'), '-d',
                os.getenv('DB_NAME', 'neuroquiz')
            ], capture_output=True, text=True)
            if result.returncode == 0:
                print("PostgreSQL готов")
                return True
            print(f"Ожидание PostgreSQL... ({i + 1}/30)")
            time.sleep(1)
        except Exception as e:
            print(f"Ошибка проверки PostgreSQL: {e}")
            time.sleep(1)
    return False


def check_redis():
    """Проверка доступности Redis"""
    for i in range(30):
        try:
            # Пробуем несколько способов проверки Redis
            result1 = subprocess.run([
                'redis-cli', '-h', 'redis', 'ping'
            ], capture_output=True, text=True, timeout=5)

            result2 = subprocess.run([
                'timeout', '5', 'redis-cli', '-h', 'redis', '--raw', 'incr', 'ping'
            ], capture_output=True, text=True)

            if result1.returncode == 0 and "PONG" in result1.stdout:
                print("Redis готов (ping)")
                return True
            elif result2.returncode == 0:
                print("Redis готов (incr)")
                return True

            print(f"Ожидание Redis... ({i + 1}/30)")
            time.sleep(1)
        except subprocess.TimeoutExpired:
            print(f"Таймаут проверки Redis... ({i + 1}/30)")
            time.sleep(1)
        except Exception as e:
            print(f"Ошибка проверки Redis: {e}")
            time.sleep(1)
    return False


def main():
    print("Ожидание сервисов...")

    if not check_postgres():
        print("Таймаут ожидания PostgreSQL")
        sys.exit(1)

    if not check_redis():
        print("Таймаут ожидания Redis - продолжаем без Redis")
        # Не выходим с ошибкой, продолжаем без Redis
        # sys.exit(1)

    print("Все сервисы готовы")


if __name__ == "__main__":
    main()