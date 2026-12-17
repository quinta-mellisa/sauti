from django.urls import re_path

from .consumers import SautiConsumer

websocket_urlpatterns = [re_path(r"^ws/sauti/(?P<session>[0-9a-f-]+)/$", SautiConsumer.as_asgi())]
