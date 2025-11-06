from django.urls import path
from . import views

app_name = "leaderboard"
urlpatterns = [
    path("global/", views.global_leaderboard, name="global"),
    path("room/<str:code>/", views.room_leaderboard, name="room"),
    path("quiz/<int:quiz_id>/", views.quiz_leaderboard, name="quiz"),
]