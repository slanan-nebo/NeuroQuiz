import random
import string
from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone  # Добавляем импорт timezone
from apps.quiz.models import Quiz, Question, Answer

User = get_user_model()


def generate_code(length=6):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))


class Room(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    creator = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=6, unique=True, default=generate_code)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} ({self.code})"


class GameSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    room = models.ForeignKey(Room, on_delete=models.CASCADE, null=True, blank=True)
    score = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'quiz', 'room')

    def __str__(self):
        return f"{self.user} - {self.quiz}"


class PlayerAnswer(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    answer = models.ForeignKey(Answer, on_delete=models.CASCADE)
    is_correct = models.BooleanField()
    response_time = models.FloatField(default=0)  # время ответа в секундах
    streak_bonus = models.IntegerField(default=0)  # бонус за серию
    speed_bonus = models.IntegerField(default=0)  # бонус за скорость
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('session', 'question')

    @property
    def total_score(self):
        base_score = 100 if self.is_correct else 0
        return base_score + self.streak_bonus + self.speed_bonus


class RoomState(models.Model):
    room = models.OneToOneField(Room, on_delete=models.CASCADE, related_name='state')
    current_question_index = models.IntegerField(default=0)
    current_state = models.CharField(max_length=20, choices=[
        ('waiting', 'Ожидание'),
        ('question', 'Вопрос'),
        ('results', 'Результаты'),
        ('finished', 'Завершено')
    ], default='waiting')
    question_start_time = models.DateTimeField(null=True, blank=True)

    def get_current_question(self):
        """Получить текущий вопрос"""
        questions = self.room.quiz.questions.all()
        if self.current_question_index < len(questions):
            return questions[self.current_question_index]
        return None

    def has_next_question(self):
        """Есть ли следующий вопрос"""
        return self.current_question_index + 1 < self.room.quiz.questions.count()

    def move_to_next_question(self):
        """Перейти к следующему вопросу"""
        if self.has_next_question():
            self.current_question_index += 1
            self.current_state = 'question'
            self.question_start_time = timezone.now()
            return True
        else:
            self.current_state = 'finished'
            return False

    def __str__(self):
        return f"State for {self.room.code}: {self.current_state}"