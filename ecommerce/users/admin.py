from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Vendor", {"fields": ("is_vendor",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Vendor", {"fields": ("is_vendor",)}),
    )
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "is_vendor",
        "is_staff",
    )
    list_filter = UserAdmin.list_filter + ("is_vendor",)
