from django import forms
from .models import Quiz

class GenerateForm(forms.Form):
    topic = forms.CharField(max_length=100, label='Тема квиза')
    count = forms.IntegerField(min_value=1, max_value=20, initial=5, label='Количество вопросов')

class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ['name', 'description', 'time_per_question', 'public']