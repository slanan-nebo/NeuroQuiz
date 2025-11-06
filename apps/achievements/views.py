from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from .models import UserAchievement

@login_required
def my_achievements(request):
    achievements = UserAchievement.objects.select_related("achievement").filter(user=request.user)
    return render(request, "achievements/my.html", {"achievements": achievements})