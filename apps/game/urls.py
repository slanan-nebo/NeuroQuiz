from django.urls import path
from . import views

app_name = "game"
urlpatterns = [
    path("room/create/", views.RoomCreateView.as_view(), name="room_create"),
    path("room/join/", views.room_join, name="room_join"),
    path("room/<str:code>/", views.room_lobby, name="room_lobby"),
    path("room/<str:code>/start/", views.room_start, name="room_start"),
    path("room/<str:code>/next/", views.next_question, name="next_question"),
    path("room/<str:code>/results/", views.show_results, name="show_results"),
    path("room/<str:code>/live/<int:idx>/", views.live_question, name="live_question"),
    path("api/questions/<str:code>/<int:idx>/", views.api_question_data, name="api_question_data"),
]