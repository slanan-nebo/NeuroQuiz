from django.contrib import admin
from .models import GlobalLeaderboard, RoomLeaderboard

@admin.register(GlobalLeaderboard)
class GlobalLeaderboardAdmin(admin.ModelAdmin):
    list_display = ("user", "quiz", "score", "created_at")

@admin.register(RoomLeaderboard)
class RoomLeaderboardAdmin(admin.ModelAdmin):
    list_display = ("user", "room", "score", "created_at")