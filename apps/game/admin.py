from django.contrib import admin
from .models import Room, GameSession, PlayerAnswer

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "creator", "is_active", "created_at")
    search_fields = ("code", "name")

@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "quiz", "room", "score", "finished_at", "created_at")
    list_filter = ("quiz", "room")

@admin.register(PlayerAnswer)
class PlayerAnswerAdmin(admin.ModelAdmin):
    list_display = ("session", "question", "is_correct", "created_at")