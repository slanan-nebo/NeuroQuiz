from django import forms
from .models import Quiz, Question, Answer


class GenerateForm(forms.Form):
    topic = forms.CharField(max_length=100, label='Тема квиза')
    count = forms.IntegerField(min_value=1, max_value=20, initial=5, label='Количество вопросов')
    public = forms.BooleanField(required=False, initial=False, label='Публичный квиз')


class QuizForm(forms.ModelForm):
    class Meta:
        model = Quiz
        fields = ['name', 'description', 'time_per_question', 'public']
class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = ['text', 'time_limit']
        widgets = {
            'text': forms.Textarea(attrs={'rows': 3}),
        }

class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ['text', 'is_correct']
        widgets = {
            'text': forms.TextInput(attrs={'placeholder': 'Текст ответа'}),
        }

AnswerFormSet = forms.inlineformset_factory(
    Question, Answer,
    form=AnswerForm,
    extra=4,
    max_num=4,
    can_delete=True
)
