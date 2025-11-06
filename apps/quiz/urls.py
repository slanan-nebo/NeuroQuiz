from django.urls import path
from . import views

app_name = "quiz"
urlpatterns = [
    path("", views.index, name="index"),
    path("quizzes/", views.QuizListView.as_view(), name="quiz_list"),
    path("quizzes/create/", views.QuizCreateView.as_view(), name="quiz_create"),
    path("quizzes/generate/", views.quiz_generate, name="quiz_generate"),
    path("quizzes/<int:pk>/", views.QuizDetailView.as_view(), name="quiz_detail"),
    path("quizzes/<int:pk>/edit/", views.QuizUpdateView.as_view(), name="quiz_edit"),
    path("quizzes/<int:pk>/add-questions/", views.add_questions_to_quiz, name="add_questions"),
    path("play/<int:pk>/", views.play_quiz, name="play_quiz"),
    path("play/question/<int:idx>/", views.play_question, name="play_question"),
    path("play/result/", views.play_result, name="play_result"),
]