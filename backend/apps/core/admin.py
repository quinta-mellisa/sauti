from django.contrib import admin

from .models import Organization, Portal, RolePermission, UserPreference


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    pass


@admin.register(Portal)
class PortalAdmin(admin.ModelAdmin):
    list_display = ("slug", "name", "organization", "enabled")


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ("portal", "role", "agent", "tool", "mode")
    list_filter = ("portal", "role", "agent", "mode")


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("portal", "user_ref", "reply_language", "explicitly_set", "set_at")
