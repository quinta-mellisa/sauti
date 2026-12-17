from django.contrib import admin

from .models import PendingAction


@admin.register(PendingAction)
class PendingActionAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "user_ref", "tool", "status")
    list_filter = ("status", "tool")
