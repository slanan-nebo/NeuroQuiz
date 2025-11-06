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
    success_url = reverse_lazy("quiz:quiz_list")

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)

@login_required
def quiz_generate(request):
    if request.method == "POST":
        form = GenerateForm(request.POST)
        if form.is_valid():
            topic = form.cleaned_data["topic"]
            count = form.cleaned_data["count"]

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
                public=False,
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