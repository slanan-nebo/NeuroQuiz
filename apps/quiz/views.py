from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, DetailView
from django.utils import timezone
from django.core.cache import cache
from django.contrib import messages

from .models import Quiz, Question, Answer
from .forms import GenerateForm, QuizForm
from .ai_gen import generate_quiz_json
from apps.game.models import GameSession, PlayerAnswer
from apps.leaderboard.models import GlobalLeaderboard
from django.views.generic import UpdateView
from django.contrib.auth.mixins import UserPassesTestMixin

from django.views.generic import UpdateView
from django.contrib.auth.mixins import UserPassesTestMixin
from .forms import QuestionForm, AnswerFormSet

from django.views.generic import DeleteView

class QuizDeleteView(UserPassesTestMixin, DeleteView):
    model = Quiz
    success_url = reverse_lazy("quiz:quiz_list")
    template_name = "quiz/quiz_confirm_delete.html"

    def test_func(self):
        quiz = self.get_object()
        return self.request.user == quiz.author

    def delete(self, request, *args, **kwargs):
        messages.success(request, "Квиз успешно удален!")
        return super().delete(request, *args, **kwargs)
class QuizUpdateView(UserPassesTestMixin, UpdateView):
    model = Quiz
    form_class = QuizForm
    template_name = "quiz/quiz_form.html"
    success_url = reverse_lazy("quiz:quiz_list")

    def test_func(self):
        quiz = self.get_object()
        return self.request.user == quiz.author

    def form_valid(self, form):
        messages.success(self.request, "Квиз успешно обновлен!")
        return super().form_valid(form)


@login_required
def quiz_questions(request, pk):
    """Управление вопросами квиза"""
    quiz = get_object_or_404(Quiz, pk=pk)

    if request.user != quiz.author:
        messages.error(request, "Вы не можете редактировать этот квиз")
        return redirect("quiz:quiz_detail", pk=pk)

    questions = quiz.questions.all()

    return render(request, "quiz/quiz_questions.html", {
        "quiz": quiz,
        "questions": questions
    })


@login_required
def add_question(request, quiz_id):
    """Добавление вопроса к квизу"""
    quiz = get_object_or_404(Quiz, id=quiz_id)

    if request.user != quiz.author:
        messages.error(request, "Вы не можете редактировать этот квиз")
        return redirect("quiz:quiz_detail", pk=quiz_id)

    if request.method == "POST":
        question_form = QuestionForm(request.POST)
        answer_formset = AnswerFormSet(request.POST)

        if question_form.is_valid() and answer_formset.is_valid():
            question = question_form.save(commit=False)
            question.quiz = quiz
            question.save()

            answers = answer_formset.save(commit=False)
            for answer in answers:
                answer.question = question
                answer.save()

            messages.success(request, "Вопрос успешно добавлен!")
            return redirect("quiz:quiz_questions", pk=quiz_id)
    else:
        question_form = QuestionForm()
        answer_formset = AnswerFormSet()

    return render(request, "quiz/question_form.html", {
        "quiz": quiz,
        "question_form": question_form,
        "answer_formset": answer_formset,
        "title": "Добавить вопрос"
    })


@login_required
def delete_question(request, quiz_id, question_id):
    """Удаление вопроса"""
    quiz = get_object_or_404(Quiz, id=quiz_id)
    question = get_object_or_404(Question, id=question_id, quiz=quiz)

    if request.user != quiz.author:
        messages.error(request, "Вы не можете удалить этот вопрос")
        return redirect("quiz:quiz_detail", pk=quiz_id)

    if request.method == "POST":
        question.delete()
        messages.success(request, "Вопрос успешно удален!")

    return redirect("quiz:quiz_questions", pk=quiz_id)
def index(request):
    return redirect('quiz:quiz_list')

class QuizListView(ListView):
    model = Quiz
    template_name = "quiz/quiz_list.html"
    context_object_name = "quizzes"

    def get_queryset(self):
        return Quiz.objects.filter(public=True)

class QuizDetailView(DetailView):
    model = Quiz
    template_name = "quiz/quiz_detail.html"
    context_object_name = "quiz"

class QuizCreateView(CreateView):
    model = Quiz
    form_class = QuizForm
    template_name = "quiz/quiz_form.html"

    def form_valid(self, form):
        form.instance.author = self.request.user
        response = super().form_valid(form)
        # После создания квиза перенаправляем на добавление первого вопроса
        return redirect("quiz:add_question", quiz_id=self.object.id)

    def get_success_url(self):
        # Этот метод все еще нужен для родительского класса
        return reverse_lazy("quiz:quiz_list")

@login_required
def quiz_generate(request):
    if request.method == "POST":
        form = GenerateForm(request.POST)
        if form.is_valid():
            topic = form.cleaned_data["topic"]
            count = form.cleaned_data["count"]
            public = form.cleaned_data["public"]

            try:
                data = generate_quiz_json(topic, count)
            except Exception as e:
                messages.error(request, f"Ошибка генерации: {e}")
                return render(request, "quiz/generate.html", {"form": form})

            quiz = Quiz.objects.create(
                author=request.user,
                name=data["name"],
                description=data.get("description", f"Квиз по теме: {topic}"),
                time_per_question=30,
                public=public,  # Добавлено поле публичности
            )

            for q_data in data["questions"]:
                question = Question.objects.create(
                    quiz=quiz,
                    text=q_data["text"],
                    time_limit=30
                )

                for idx, ans_text in enumerate(q_data["answers"]):
                    Answer.objects.create(
                        question=question,
                        text=ans_text,
                        is_correct=(idx == q_data["correct"])
                    )

            messages.success(request, "Квиз успешно сгенерирован!")
            return redirect("quiz:quiz_detail", pk=quiz.id)
    else:
        form = GenerateForm()

    return render(request, "quiz/generate.html", {"form": form})
@login_required
def play_quiz(request, pk):
    quiz = get_object_or_404(Quiz, pk=pk)

    # Check cooldown
    last_session = GameSession.objects.filter(
        user=request.user,
        quiz=quiz,
        room__isnull=True
    ).order_by("-created_at").first()

    if last_session and (timezone.now() - last_session.created_at).total_seconds() < 24 * 3600:
        left = 24 * 3600 - int((timezone.now() - last_session.created_at).total_seconds())
        return render(request, "quiz/cooldown.html", {"left": left})

    # Create new game session
    session = GameSession.objects.create(
        user=request.user,
        quiz=quiz,
        created_at=timezone.now()
    )

    request.session['current_session_id'] = session.id
    return redirect("quiz:play_question", idx=0)

@login_required
def play_question(request, idx):
    session_id = request.session.get('current_session_id')
    if not session_id:
        return redirect('quiz:quiz_list')

    session = get_object_or_404(GameSession, id=session_id, user=request.user)
    quiz = session.quiz
    questions = list(quiz.questions.all())

    if idx >= len(questions):
        return redirect("quiz:play_result")

    question = questions[idx]
    is_last = idx == len(questions) - 1

    if request.method == "POST":
        answer_id = request.POST.get("answer")
        if answer_id:
            answer = get_object_or_404(Answer, pk=answer_id, question=question)
            PlayerAnswer.objects.create(
                session=session,
                question=question,
                answer=answer,
                is_correct=answer.is_correct
            )

            if is_last:
                session.finished_at = timezone.now()
                correct_answers = PlayerAnswer.objects.filter(session=session, is_correct=True).count()
                session.score = correct_answers * 100
                session.save()

                # Add to global leaderboard
                GlobalLeaderboard.objects.create(
                    user=request.user,
                    quiz=quiz,
                    score=session.score
                )

                return redirect("quiz:play_result")

            return redirect("quiz:play_question", idx=idx + 1)

    return render(request, "quiz/play_question.html", {
        "quiz": quiz,
        "question": question,
        "answers": question.answers.all(),
        "idx": idx + 1,
        "total": len(questions),
        "is_last": is_last,
        "time_limit": question.time_limit,
    })

@login_required
def play_result(request):
    session_id = request.session.get('current_session_id')
    if not session_id:
        return redirect('quiz:quiz_list')

    session = get_object_or_404(GameSession, id=session_id, user=request.user)
    quiz = session.quiz
    correct = PlayerAnswer.objects.filter(session=session, is_correct=True).count()
    total = PlayerAnswer.objects.filter(session=session).count()
    percent = round(correct / total * 100) if total else 0

    # Clear session
    if 'current_session_id' in request.session:
        del request.session['current_session_id']

    return render(request, "quiz/play_result.html", {
        "quiz": quiz,
        "correct": correct,
        "total": total,
        "percent": percent,
        "score": session.score,
    })