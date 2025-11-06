from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.staticfiles.urls import staticfiles_urlpatterns

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.quiz.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("game/", include("apps.game.urls")),
    path("leaderboard/", include("apps.leaderboard.urls")),
    path("achievements/", include("apps.achievements.urls")),
]

# Обслуживание статических файлов в разработке
if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)