from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from apps.game.models import GameSession
from apps.achievements.models import Achievement, UserAchievement

@receiver(post_save, sender=GameSession)
def check_achievements(sender, instance, created, **kwargs):
    if not created or instance.room:  # только личные прохождения
        return

    user = instance.user
    quiz = instance.quiz

    # first_quiz
    if GameSession.objects.filter(user=user, room__isnull=True).count() == 1:
        ach, created_ach = Achievement.objects.get_or_create(
            code="first_quiz",
            defaults={
                "name": "Первый шаг",
                "description": "Пройден первый квиз",
                "manual": False
            }
        )
        if created_ach:
            UserAchievement.objects.get_or_create(user=user, achievement=ach)

    # ten_quizzes
    passed = GameSession.objects.filter(user=user, room__isnull=True).count()
    if passed >= 10:
        ach, created_ach = Achievement.objects.get_or_create(
            code="ten_quizzes",
            defaults={
                "name": "Марафонец",
                "description": "Пройдено 10 квизов",
                "manual": False
            }
        )
        if created_ach:
            UserAchievement.objects.get_or_create(user=user, achievement=ach)

    # perfect
    answers = instance.answers.all()
    if answers and all(a.is_correct for a in answers):
        ach, created_ach = Achievement.objects.get_or_create(
            code="perfect",
            defaults={
                "name": "Идеалист",
                "description": "100 % правильных ответов в квизе",
                "manual": False
            }
        )
        if created_ach:
            UserAchievement.objects.get_or_create(user=user, achievement=ach)

    # speed_demon
    if instance.finished_at and instance.created_at:
        duration = (instance.finished_at - instance.created_at).total_seconds()
        if duration <= 60:
            ach, created_ach = Achievement.objects.get_or_create(
                code="speed_demon",
                defaults={
                    "name": "Быстрый",
                    "description": "Квиз пройден меньше чем за 60 секунд",
                    "manual": False
                }
            )
            if created_ach:
                UserAchievement.objects.get_or_create(user=user, achievement=ach)