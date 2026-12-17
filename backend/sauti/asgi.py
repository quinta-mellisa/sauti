import os

from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "sauti.settings")
django_asgi = get_asgi_application()

from apps.widget.routing import websocket_urlpatterns  # noqa: E402  (after Django is ready)

application = ProtocolTypeRouter({"http": django_asgi, "websocket": URLRouter(websocket_urlpatterns)})
