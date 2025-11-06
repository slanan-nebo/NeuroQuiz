from django.urls import path
from . import views

app_name = "game"
urlpatterns = [
    path("room/create/", views.RoomCreateView.as_view(), name="room_create"),
    path("room/join/", views.room_join, name="room_join"),
    path("room/<str:code>/", views.room_lobby, name="room_lobby"),
    path("room/<str:code>/waiting/", views.waiting_room, name="waiting_room"),
    path("room/<str:code>/start/", views.room_start, name="room_start"),
    path("room/<str:code>/demo/", views.teacher_demo, name="teacher_demo"),
    path("room/<str:code>/next/", views.next_question, name="next_question"),
    path("room/<str:code>/results/", views.show_results, name="show_results"),
    path("room/<str:code>/live/", views.live_question, name="live_question"),
    path("room/<str:code>/finished/", views.game_finished, name="game_finished"),
    path("api/questions/<str:code>/<int:idx>/", views.api_question_data, name="api_question_data"),
    path("api/room_state/<str:code>/", views.api_room_state, name="api_room_state"),
    path("quiz/<int:quiz_id>/", views.quiz_leaderboard, name="quiz"),
    path("room/create/quiz/<int:quiz_id>/", views.room_create_from_quiz, name="room_create_quiz"),
]