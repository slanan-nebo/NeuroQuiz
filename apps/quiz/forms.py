from django import forms
from django.forms import inlineformset_factory
from .models import Quiz, Question, Answer

class GenerateForm(forms.Form):
    topic = forms.CharField(max_length=100, label='Тема квиза')
    count = forms.IntegerField(min_value=1, max_value=20, initial=5, label='Количество вопросов')

class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ['name', 'description', 'time_per_question', 'public']

class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['text', 'time_limit']

class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ['text', 'is_correct']

# Formset для вопросов
QuestionFormSet = inlineformset_factory(
    Quiz, Question,
    form=QuestionForm,
    extra=1,
    can_delete=True
)

# Formset для ответов
AnswerFormSet = inlineformset_factory(
    Question, Answer,
    form=AnswerForm,
    extra=4,
    can_delete=True
)