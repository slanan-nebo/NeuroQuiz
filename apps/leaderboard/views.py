from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import GlobalLeaderboard, RoomLeaderboard

@login_required
def global_leaderboard(request):
    board = GlobalLeaderboard.objects.select_related("user", "quiz").order_by("-score")[:50]
    return render(request, "leaderboard/global.html", {"board": board})

@login_required
def room_leaderboard(request, code):
    board = RoomLeaderboard.objects.select_related("user").filter(room__code=code).order_by("-score")[:50]
    return render(request, "leaderboard/room.html", {"board": board, "code": code})