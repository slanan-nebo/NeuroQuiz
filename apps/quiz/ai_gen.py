import os
import json
import hashlib
from django.core.cache import cache
import requests

URL = "https://openrouter.ai/api/v1/chat/completions"
HEADERS = {
    "Authorization": f"Bearer {os.getenv('OPENROUTER_KEY')}",
    "HTTP-Referer": "http://127.0.0.1:8000",
    "X-Title": "NeuroQuiz",
}

def build_prompt(topic: str, count: int) -> str:
    return (
        f"Создай квиз на тему «{topic}» из {count} вопросов. "
        "Каждый вопрос имеет 4 варианта ответа, один верный. "
        'Верни **чистый** JSON вида: {"name":"...","description":"...","questions":'
        '[{"text":"...","answers":["...","...","...","..."],"correct":0}]}'
    )

def generate_quiz_json(topic: str, count: int = 5) -> dict:
    cache_key = hashlib.md5(f"{topic}_{count}".encode()).hexdigest()
    if (cached := cache.get(cache_key)):
        return cached

    payload = {
        "model": "openai/gpt-3.5-turbo",
        "messages": [{"role": "user", "content": build_prompt(topic, count)}],
        "temperature": 0.3,
        "max_tokens": 1500,
    }

    try:
        resp = requests.post(URL, headers=HEADERS, json=payload, timeout=60)
        resp.raise_for_status()
        content = resp.json()["choices"][0]["message"]["content"]
        quiz_json = json.loads(content)
        cache.set(cache_key, quiz_json, 30 * 60)
        return quiz_json
    except Exception as e:
        # Fallback dummy data
        return {
            "name": f"Квиз по теме: {topic}",
            "description": f"Автоматически сгенерированный квиз на тему {topic}",
            "questions": [
                {
                    "text": f"Пример вопроса по теме {topic}?",
                    "answers": ["Правильный ответ", "Неправильный ответ 1", "Неправильный ответ 2", "Неправильный ответ 3"],
                    "correct": 0
                }
                for _ in range(count)
            ]
        }