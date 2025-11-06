from django.urls import path
from . import views

app_name = "quiz"
urlpatterns = [
    path("", views.index, name="index"),
    path("quizzes/", views.QuizListView.as_view(), name="quiz_list"),
    path("quizzes/create/", views.QuizCreateView.as_view(), name="quiz_create"),
    path("quizzes/generate/", views.quiz_generate, name="quiz_generate"),
    path("quizzes/<int:pk>/", views.QuizDetailView.as_view(), name="quiz_detail"),
    path("play/<int:pk>/", views.play_quiz, name="play_quiz"),
    path("play/question/<int:idx>/", views.play_question, name="play_question"),
    path("play/result/", views.play_result, name="play_result"),
    path("quizzes/<int:pk>/edit/", views.QuizUpdateView.as_view(), name="quiz_edit"),
    path("quizzes/<int:pk>/edit/", views.QuizUpdateView.as_view(), name="quiz_edit"),
    path("quizzes/<int:pk>/questions/", views.quiz_questions, name="quiz_questions"),
    path("quizzes/<int:quiz_id>/questions/add/", views.add_question, name="add_question"),
    path("quizzes/<int:quiz_id>/questions/<int:question_id>/delete/", views.delete_question, name="delete_question"),
    path("quizzes/<int:pk>/delete/", views.QuizDeleteView.as_view(), name="quiz_delete"),
]