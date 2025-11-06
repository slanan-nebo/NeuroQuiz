from django.urls import path
from . import views

app_name = "achievements"
urlpatterns = [
    path("my/", views.my_achievements, name="my"),
]