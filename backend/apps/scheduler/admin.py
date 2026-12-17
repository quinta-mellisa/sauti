from django.contrib import admin

from .models import Notification, SeenItem

admin.site.register(Notification)
admin.site.register(SeenItem)
