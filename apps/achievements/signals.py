from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from apps.game.models import GameSession, PlayerAnswer
from apps.achievements.models import Achievement, UserAchievement


@receiver(post_save, sender=GameSession)
def check_achievements(sender, instance, created, **kwargs):
    # Проверяем достижения только когда игра завершена
    if not instance.finished_at:
        return

    user = instance.user

    # first_quiz - первый завершенный квиз
    completed_sessions = GameSession.objects.filter(
        user=user,
        finished_at__isnull=False
    )

    if completed_sessions.count() == 1:
        award_achievement(user, "first_quiz", {
            "name": "Первый шаг",
            "description": "Пройден первый квиз",
            "manual": False
        })

    # ten_quizzes - 10 завершенных квизов
    if completed_sessions.count() >= 10:
        award_achievement(user, "ten_quizzes", {
            "name": "Марафонец",
            "description": "Пройдено 10 квизов",
            "manual": False
        })

    # perfect - 100% правильных ответов
    answers = instance.answers.all()
    if answers and all(a.is_correct for a in answers):
        award_achievement(user, "perfect", {
            "name": "Идеалист",
            "description": "100% правильных ответов в квизе",
            "manual": False
        })

    # speed_demon - квиз пройден быстро
    if instance.finished_at and instance.created_at:
        duration = (instance.finished_at - instance.created_at).total_seconds()
        if duration <= 60:  # 60 секунд
            award_achievement(user, "speed_demon", {
                "name": "Быстрый",
                "description": "Квиз пройден меньше чем за 60 секунд",
                "manual": False
            })

    # teacher_5 - учитель создал 5 квизов
    if user.role == 'teacher':
        created_quizzes = user.quiz_set.count()
        if created_quizzes >= 5:
            award_achievement(user, "teacher_5", {
                "name": "Учитель",
                "description": "Создано 5 квизов",
                "manual": False
            })


def award_achievement(user, code, defaults):
    """Вспомогательная функция для выдачи достижений"""
    try:
        achievement, created = Achievement.objects.get_or_create(
            code=code,
            defaults=defaults
        )
        if created or not UserAchievement.objects.filter(user=user, achievement=achievement).exists():
            UserAchievement.objects.create(user=user, achievement=achievement)
            print(f"Achievement {code} awarded to {user.username}")
    except Exception as e:
        print(f"Error awarding achievement {code}: {e}")