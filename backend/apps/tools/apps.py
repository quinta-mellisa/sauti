from django.apps import AppConfig


class ToolsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tools"
    label = "tools"

    def ready(self):
        from . import finance, hr, procurement, workflows  # noqa: F401  (importing registers the tools)
