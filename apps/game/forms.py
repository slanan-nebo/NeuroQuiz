from django import forms
from apps.quiz.models import Quiz

class RoomForm(forms.ModelForm):
    quiz = forms.ModelChoiceField(
        queryset=Quiz.objects.all(),
        empty_label=None,
        label="Квиз"
    )

    class Meta:
        from .models import Room
        model = Room
        fields = ['name', 'quiz']