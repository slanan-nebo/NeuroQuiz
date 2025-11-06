import os
import json
import hashlib
from django.core.cache import cache
import requests


def generate_quiz_json(topic: str, count: int = 5) -> dict:
    """
    Генерация квиза через OpenRouter API
    """
    cache_key = hashlib.md5(f"{topic}_{count}".encode()).hexdigest()

    # Проверяем кэш
    if cached := cache.get(cache_key):
        print("Using cached quiz data")
        return cached

    api_key = os.getenv('OPENROUTER_KEY')
    if not api_key:
        print("OPENROUTER_KEY not found in environment")
        return get_fallback_data(topic, count)

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://neuroquiz.com",
        "X-Title": "NeuroQuiz",
    }

    # Более четкий промпт
    prompt = f"""
    Создай образовательный квиз на тему "{topic}". Квиз должен содержать {count} вопросов.

    ТРЕБОВАНИЯ:
    1. Каждый вопрос должен иметь 4 варианта ответа
    2. Только один вариант ответа должен быть правильным
    3. Вопросы должны быть разнообразными и проверять разные аспекты темы
    4. Ответы должны быть четкими и понятными

    ФОРМАТ ОТВЕТА - только чистый JSON без каких-либо дополнительных комментариев:
    {{
        "name": "Название квиза на тему {topic}",
        "description": "Интересное описание квиза",
        "questions": [
            {{
                "text": "Текст вопроса 1",
                "answers": ["Ответ А", "Ответ Б", "Ответ В", "Ответ Г"],
                "correct": 0
            }}
        ]
    }}

    Поле "correct" должно содержать индекс правильного ответа (0-3).
    """

    payload = {
        "model": "openai/gpt-oss-20b:free",
        "messages": [
            {
                "role": "system",
                "content": "Ты - опытный преподаватель, создающий образовательные квизы. Отвечай только в формате JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "temperature": 0.7,
    }

    try:
        print(f"Sending request to OpenRouter for topic: {topic}")
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )

        print(f"Response status: {response.status_code}")

        if response.status_code != 200:
            print(f"API error: {response.status_code} - {response.text}")
            return get_fallback_data(topic, count)

        data = response.json()
        print("OpenRouter response received successfully")

        if "choices" not in data or not data["choices"]:
            print("No choices in response")
            return get_fallback_data(topic, count)

        content = data["choices"][0]["message"]["content"]
        print(f"Raw content: {content[:200]}...")

        # Очистка контента от markdown и лишних символов
        cleaned_content = clean_json_content(content)

        # Парсинг JSON
        quiz_data = json.loads(cleaned_content)

        # Валидация структуры
        if not validate_quiz_structure(quiz_data, count):
            print("Invalid quiz structure, using fallback")
            return get_fallback_data(topic, count)

        # Сохраняем в кэш
        cache.set(cache_key, quiz_data, 3600)  # Кэшируем на 1 час
        print("Quiz generated successfully")
        return quiz_data

    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}")
        print(f"Content that failed to parse: {content[:500]}")
        return get_fallback_data(topic, count)
    except Exception as e:
        print(f"General error in quiz generation: {e}")
        import traceback
        print(traceback.format_exc())
        return get_fallback_data(topic, count)


def clean_json_content(content: str) -> str:
    """Очистка JSON контента от markdown и лишних символов"""
    # Удаляем markdown code blocks
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "```" in content:
        content = content.split("```")[1]

    # Удаляем начальные и конечные пробелы, переносы строк
    content = content.strip()

    # Удаляем возможные BOM символы
    content = content.replace('\ufeff', '')

    return content


def validate_quiz_structure(quiz_data: dict, expected_questions: int) -> bool:
    """Валидация структуры сгенерированного квиза"""
    try:
        required_fields = ["name", "description", "questions"]
        if not all(field in quiz_data for field in required_fields):
            return False

        if not isinstance(quiz_data["questions"], list):
            return False

        if len(quiz_data["questions"]) != expected_questions:
            print(f"Expected {expected_questions} questions, got {len(quiz_data['questions'])}")
            # Не считаем это критической ошибкой, продолжаем

        for question in quiz_data["questions"]:
            if "text" not in question or "answers" not in question or "correct" not in question:
                return False

            if not isinstance(question["answers"], list) or len(question["answers"]) != 4:
                return False

            if not isinstance(question["correct"], int) or question["correct"] not in [0, 1, 2, 3]:
                return False

        return True

    except Exception as e:
        print(f"Validation error: {e}")
        return False


def get_fallback_data(topic: str, count: int) -> dict:
    """Возвращает fallback данные при ошибке генерации"""
    questions = []
    for i in range(count):
        questions.append({
            "text": f"Вопрос {i + 1} по теме '{topic}'?",
            "answers": [
                "Правильный ответ",
                "Неправильный вариант 1",
                "Неправильный вариант 2",
                "Неправильный вариант 3"
            ],
            "correct": 0
        })

    return {
        "name": f"Квиз: {topic}",
        "description": f"Автоматически сгенерированный квиз на тему {topic}",
        "questions": questions
    }