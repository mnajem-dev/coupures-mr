from django.contrib import admin

from .models import Device, Subscription, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("full_name", "phone", "role", "operator", "is_blocked", "created_at")
    list_filter = ("role", "operator", "is_blocked")
    search_fields = ("full_name", "phone")


admin.site.register(Subscription)
admin.site.register(Device)
