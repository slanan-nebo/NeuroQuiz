from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.views.generic import CreateView
from django.utils import timezone
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync

from .models import Room, GameSession
from apps.quiz.models import Quiz
from .forms import RoomForm

@login_required
def room_join(request):
    if request.method == "POST":
        code = request.POST.get("code", "").upper()
        room = get_object_or_404(Room, code=code, is_active=True)

        # Create or get game session for user
        session, created = GameSession.objects.get_or_create(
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

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"room_{code}",
        {
            "type": "game_start",
            "first_question_url": reverse_lazy("game:live_question", kwargs={"code": code, "idx": 0})
        }
    )

    return redirect("game:live_question", code=code, idx=0)

@login_required
def live_question(request, code, idx):
    room = get_object_or_404(Room, code=code)
    questions = room.quiz.questions.all()

    if idx >= len(questions):
        return redirect("game:room_lobby", code=code)

    question = questions[idx]
    is_creator = request.user == room.creator

    return render(request, "game/live_question.html", {
        "room": room,
        "question": question,
        "question_index": idx,
        "total_questions": len(questions),
        "time_limit": question.time_limit,
        "is_creator": is_creator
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