from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import Room, GameSession, RoomState
from apps.quiz.models import Quiz
from .forms import RoomForm
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import Room, GameSession, RoomState
from apps.quiz.models import Quiz
from .forms import RoomForm


@login_required
def room_join(request):
    """Присоединение к комнате"""
    if request.method == "POST":
        code = request.POST.get("code", "").upper()
        room = get_object_or_404(Room, code=code, is_active=True)

        # Создаем игровую сессию для пользователя
        GameSession.objects.get_or_create(
            user=request.user,
            room=room,
            quiz=room.quiz,
            defaults={'created_at': timezone.now()}
        )

        # Перенаправляем на страницу ожидания
        return redirect("game:waiting_room", code=code)
    return render(request, "game/room_join.html")


@login_required
def waiting_room(request, code):
    """Страница ожидания для учеников"""
    room = get_object_or_404(Room, code=code)

    # Проверяем, является ли пользователь участником комнаты
    if not GameSession.objects.filter(user=request.user, room=room).exists():
        return redirect("game:room_join")

    return render(request, "game/waiting_room.html", {
        "room": room,
        "is_creator": request.user == room.creator
    })


@login_required
def room_lobby(request, code):
    """Лобби комнаты (только для создателя)"""
    room = get_object_or_404(Room, code=code)

    # Только создатель может видеть лобби
    if request.user != room.creator:
        return redirect("game:waiting_room", code=code)

    players = GameSession.objects.filter(room=room).select_related('user')

    # Получаем или создаем состояние комнаты
    room_state, created = RoomState.objects.get_or_create(room=room)

    return render(request, "game/room_lobby.html", {
        "room": room,
        "players": players,
        "is_creator": True,
        "room_state": room_state
    })


@login_required
def room_start(request, code):
    """Начало игры"""
    room = get_object_or_404(Room, code=code, creator=request.user)

    # Создаем или сбрасываем состояние комнаты
    room_state, created = RoomState.objects.get_or_create(room=room)
    room_state.current_question_index = 0
    room_state.current_state = 'question'
    room_state.question_start_time = timezone.now()
    room_state.save()

    # Уведомляем всех участников через WebSocket
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {
            "type": "game_started",
            "question_index": 0
        }
    )

    return redirect("game:live_question", code=code)


@login_required
def next_question(request, code):
    """Переход к следующему вопросу"""
    room = get_object_or_404(Room, code=code, creator=request.user)
    room_state = get_object_or_404(RoomState, room=room)

    if room_state.move_to_next_question():
        room_state.save()

        # Уведомляем всех участников
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"room_{code}",
            {
                "type": "question_started",
                "question_index": room_state.current_question_index
            }
        )

        return JsonResponse({
            "status": "success",
            "next_index": room_state.current_question_index,
            "has_next": room_state.has_next_question()
        })
    else:
        # Игра завершена
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"room_{code}",
            {"type": "game_finished"}
        )

        return JsonResponse({
            "status": "finished"
        })


@login_required
@csrf_exempt
def show_results(request, code):
    """Показать результаты текущего вопроса"""
    room = get_object_or_404(Room, code=code)
    room_state = get_object_or_404(RoomState, room=room)

    # Только создатель может запускать показ результатов
    if request.method == "POST" and request.user == room.creator:
        room_state.current_state = 'results'
        room_state.save()

        # Рассчитываем и отправляем результаты
        results = calculate_question_results(room, room_state)

        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"room_{code}",
            {
                "type": "question_results",
                "results": results
            }
        )

        return JsonResponse({"status": "success"})

    return JsonResponse({"error": "Method not allowed"}, status=405)


@login_required
def api_question_data(request, code, idx):
    """API для получения данных вопроса"""
    room = get_object_or_404(Room, code=code)
    room_state = get_object_or_404(RoomState, room=room)

    # Используем текущий индекс из состояния комнаты, если не указан явно
    if idx is None:
        idx = room_state.current_question_index

    questions = room.quiz.questions.all()

    if idx >= len(questions):
        return JsonResponse({"error": "Question not found"}, status=404)

    question = questions[idx]

    return JsonResponse({
        "text": question.text,
        "time_limit": question.time_limit,
        "answers": [
            {"id": answer.id, "text": answer.text}
            for answer in question.answers.all()
        ]
    })


@login_required
def api_room_state(request, code):
    """API для получения состояния комнаты"""
    room = get_object_or_404(Room, code=code)
    room_state, created = RoomState.objects.get_or_create(room=room)

    return JsonResponse({
        "current_state": room_state.current_state,
        "current_question_index": room_state.current_question_index,
        "total_questions": room.quiz.questions.count(),
        "has_next_question": room_state.has_next_question()
    })


@login_required
def live_question(request, code):
    """Страница с текущим вопросом"""
    room = get_object_or_404(Room, code=code)
    room_state, created = RoomState.objects.get_or_create(room=room)

    # Проверяем, является ли пользователь участником
    if not GameSession.objects.filter(user=request.user, room=room).exists():
        return redirect("game:room_join")

    questions = room.quiz.questions.all()
    current_question = room_state.get_current_question()

    if not current_question:
        # Вопросы закончились
        return render(request, "game/game_finished.html", {
            "room": room,
            "is_creator": request.user == room.creator
        })

    return render(request, "game/live_question.html", {
        "room": room,
        "question": current_question,
        "question_index": room_state.current_question_index,
        "total_questions": len(questions),
        "time_limit": current_question.time_limit,
        "is_creator": request.user == room.creator,
        "room_state": room_state
    })


def calculate_question_results(room, room_state):
    """Рассчитать результаты текущего вопроса"""
    from .models import PlayerAnswer

    current_question = room_state.get_current_question()
    if not current_question:
        return {}

    # Собираем статистику по вопросу
    answers = PlayerAnswer.objects.filter(
        question=current_question,
        session__room=room
    )

    correct_answers = answers.filter(is_correct=True)
    correct_answer_obj = current_question.answers.filter(is_correct=True).first()

    # Получаем текущий лидерборд
    sessions = GameSession.objects.filter(room=room).order_by('-score')[:10]
    leaderboard = [
        {"username": session.user.username, "score": session.score}
        for session in sessions
    ]

    return {
        'question_id': current_question.id,
        'correct_answer': correct_answer_obj.text if correct_answer_obj else "Не указан",
        'total_players': answers.count(),
        'correct_count': correct_answers.count(),
        'incorrect_count': answers.filter(is_correct=False).count(),
        'leaderboard': leaderboard
    }


@login_required
def room_start(request, code):
    """Начало игры - перенаправляет учителя на демо страницу"""
    room = get_object_or_404(Room, code=code, creator=request.user)

    # Создаем или сбрасываем состояние комнаты
    room_state, created = RoomState.objects.get_or_create(room=room)
    room_state.current_question_index = 0
    room_state.current_state = 'question'
    room_state.question_start_time = timezone.now()
    room_state.save()

    # Уведомляем всех участников через WebSocket
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {
            "type": "game_started",
            "question_index": 0
        }
    )

    # Учитель идет на демо страницу, ученики - на страницу вопроса
    return redirect("game:teacher_demo", code=code)


@login_required
def teacher_demo(request, code):
    """Демонстрационная страница для учителя"""
    room = get_object_or_404(Room, code=code)

    # Только создатель комнаты может видеть демо страницу
    if request.user != room.creator:
        return redirect("game:live_question", code=code)

    room_state = get_object_or_404(RoomState, room=room)
    questions = room.quiz.questions.all()
    current_question = room_state.get_current_question()

    if not current_question:
        return redirect("game:game_finished", code=code)

    return render(request, "game/teacher_demo.html", {
        "room": room,
        "question": current_question,
        "question_index": room_state.current_question_index,
        "total_questions": len(questions),
        "time_limit": current_question.time_limit,
    })


@login_required
def game_finished(request, code):
    """Страница завершения игры"""
    room = get_object_or_404(Room, code=code)

    # Устанавливаем время завершения для всех сессий в комнате
    GameSession.objects.filter(
        room=room,
        finished_at__isnull=True
    ).update(finished_at=timezone.now())

    return render(request, "game/game_finished.html", {
        "room": room,
        "is_creator": request.user == room.creator
    })
@login_required
def quiz_leaderboard(request, quiz_id):
    """Лидерборд по конкретному квизу"""
    quiz = get_object_or_404(Quiz, id=quiz_id)

    # Суммируем очки по всем сессиям этого квиза
    from django.db.models import Sum
    from apps.game.models import GameSession

    leaderboard = GameSession.objects.filter(
        quiz=quiz,
        room__isnull=True
    ).values(
        'user__username'
    ).annotate(
        total_score=Sum('score')
    ).order_by('-total_score')[:50]

    return render(request, "leaderboard/quiz.html", {
        "quiz": quiz,
        "leaderboard": leaderboard
    })


@login_required
def room_create_from_quiz(request, quiz_id):
    """Создание комнаты из конкретного квиза"""
    quiz = get_object_or_404(Quiz, id=quiz_id, author=request.user)

    if request.method == "POST":
        form = RoomForm(request.POST)
        if form.is_valid():
            room = form.save(commit=False)
            room.creator = request.user
            room.quiz = quiz  # Используем выбранный квиз
            room.save()
            return redirect("game:room_lobby", code=room.code)
    else:
        form = RoomForm(initial={'quiz': quiz, 'name': f"Комната: {quiz.name}"})

    return render(request, "game/room_create.html", {
        "form": form,
        "quiz": quiz
    })
class RoomCreateView(CreateView):
    model = Room
    form_class = RoomForm
    template_name = "game/room_create.html"

    def form_valid(self, form):
        form.instance.creator = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("game:room_lobby", kwargs={"code": self.object.code})
