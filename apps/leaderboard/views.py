from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from .models import GlobalLeaderboard, RoomLeaderboard
from ..quiz.models import Quiz


@login_required
def global_leaderboard(request):
    """Глобальный лидерборд - сумма очков по всем квизам"""
    from django.db.models import Sum
    from apps.game.models import GameSession

    leaderboard = GameSession.objects.filter(
        room__isnull=True
    ).values(
        'user__username'
    ).annotate(
        total_score=Sum('score')
    ).order_by('-total_score')[:50]

    return render(request, "leaderboard/global.html", {
        "leaderboard": leaderboard,
        "is_global": True
    })
@login_required
def room_leaderboard(request, code):
    board = RoomLeaderboard.objects.select_related("user").filter(room__code=code).order_by("-score")[:50]
    return render(request, "leaderboard/room.html", {"board": board, "code": code})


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