from django.contrib import admin
from django.urls import include, path, re_path
from django.views.generic import RedirectView

from apps.core.views import health
from apps.widget import views as w

urlpatterns = [
    path("", RedirectView.as_view(url="/console/")),
    path("console/", include("apps.console.urls")),
    path("admin/", admin.site.urls),
    path("api/v1/health", health),
    path("api/v1/session", w.create_session),
    path("api/v1/message", w.message),
    path("api/v1/decision", w.decision),
    path("api/v1/language", w.language),
    path("api/v1/queue", w.queue),
    path("api/v1/queue/<int:pa_id>/decide", w.queue_decide),
    path("api/v1/value", w.value),
    path("api/v1/transcribe", w.transcribe_audio),
    path("widget/loader.js", w.loader_js),
    re_path(r"^widget/panel/(?P<path>.*)$", w.panel),
]
