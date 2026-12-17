from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.overview),
    path("login/", v.login),
    path("logout/", v.logout),
    path("chat/", v.chat),
    path("chat/token/", v.chat_token),
    path("business-central/", v.business_central),
    path("portals/", v.portals),
    path("portals/<slug:slug>/", v.portal_detail),
    path("portals/<slug:slug>/new-key/", v.new_key),
    path("portals/<slug:slug>/toggle/", v.toggle),
    path("portals/<slug:slug>/guide/", v.download_guide),
]
