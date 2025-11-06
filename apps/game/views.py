from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.utils import timezone
from django.http import JsonResponse
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import time

from .models import Room, GameSession, RoomState  # Добавляем RoomState в импорт
from apps.quiz.models import Quiz
from .forms import RoomForm


@login_required
def room_join(request):
    if request.method == "POST":
        code = request.POST.get("code", "").upper()
        room = get_object_or_404(Room, code=code, is_active=True)

        # Create game session for user
        GameSession.objects.get_or_create(
            user=request.user,
            room=room,
            quiz=room.quiz,
            defaults={'created_at': timezone.now()}
        )

        return redirect("game:room_lobby", code=code)
    return render(request, "game/room_join.html")


@login_required
def room_lobby(request, code):
    room = get_object_or_404(Room, code=code)
    players = GameSession.objects.filter(room=room).select_related('user')
    is_creator = request.user == room.creator

    return render(request, "game/room_lobby.html", {
        "room": room,
        "players": players,
        "is_creator": is_creator
    })


@login_required
def room_start(request, code):
    room = get_object_or_404(Room, code=code, creator=request.user)

    # Создаем или сбрасываем состояние комнаты
    room_state, created = RoomState.objects.get_or_create(room=room)
    room_state.current_question_index = 0
    room_state.current_state = 'question'
    room_state.question_start_time = timezone.now()
    room_state.save()

    # Запускаем первый вопрос
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {
            "type": "question_started",
            "question_index": 0
        }
    )

    return redirect("game:live_question", code=code, idx=0)


@login_required
def next_question(request, code):
    room = get_object_or_404(Room, code=code, creator=request.user)
    room_state = get_object_or_404(RoomState, room=room)

    # Переходим к следующему вопросу
    room_state.current_question_index += 1
    room_state.current_state = 'question'
    room_state.question_start_time = timezone.now()

    if room_state.current_question_index >= room.quiz.questions.count():
        room_state.current_state = 'finished'
        room_state.save()

        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"room_{code}",
            {"type": "game_finished"}
        )
        return redirect("game:room_lobby", code=code)

    room_state.save()

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {
            "type": "question_started",
            "question_index": room_state.current_question_index
        }
    )

    return redirect("game:live_question", code=code, idx=room_state.current_question_index)


@login_required
def show_results(request, code):
    room = get_object_or_404(Room, code=code, creator=request.user)

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {"type": "show_results"}
    )

    return JsonResponse({"status": "success"})


@login_required
def live_question(request, code, idx):
    room = get_object_or_404(Room, code=code)
    questions = room.quiz.questions.all()

    if idx >= len(questions):
        return redirect("game:room_lobby", code=code)

    question = questions[idx]

    # Получаем состояние комнаты
    room_state, created = RoomState.objects.get_or_create(room=room)

    # Если состояние не совпадает, обновляем его
    if room_state.current_question_index != idx:
        room_state.current_question_index = idx
        room_state.current_state = 'question'
        room_state.question_start_time = timezone.now()
        room_state.save()

    return render(request, "game/live_question.html", {
        "room": room,
        "question": question,
        "question_index": idx,
        "total_questions": len(questions),
        "time_limit": question.time_limit,
        "is_creator": request.user == room.creator
    })


@login_required
def api_question_data(request, code, idx):
    room = get_object_or_404(Room, code=code)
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


class RoomCreateView(CreateView):
    model = Room
    form_class = RoomForm
    template_name = "game/room_create.html"

    def form_valid(self, form):
        form.instance.creator = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("game:room_lobby", kwargs={"code": self.object.code})