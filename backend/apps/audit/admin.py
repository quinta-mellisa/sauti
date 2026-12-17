from django.contrib import admin

from .models import AuditLog, ToolValue, UsageEvent


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "portal", "user_ref", "role", "tool", "outcome")
    list_filter = ("portal", "role", "tool", "outcome")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ToolValue)
class ToolValueAdmin(admin.ModelAdmin):
    list_display = ("tool", "manual_minutes")


@admin.register(UsageEvent)
class UsageEventAdmin(admin.ModelAdmin):
    list_display = ("created_at", "portal", "user_ref", "agent", "tool", "completed", "minutes_saved")
    list_filter = ("portal", "agent", "completed")
