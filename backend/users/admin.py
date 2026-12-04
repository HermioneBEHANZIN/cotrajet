from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, Vehicle


class VehicleInline(admin.TabularInline):
    model = Vehicle
    extra = 0


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "id",
        "full_name",
        "email",
        "phone",
        "role",
        "average_rating",
        "is_active",
        "is_staff",
    )
    list_filter = ("role", "is_active", "is_staff", "created_at")
    search_fields = ("full_name", "email", "phone")
    ordering = ("-created_at",)

    fieldsets = (
        (None, {"fields": ("email", "phone", "password")}),
        ("Informations personnelles", {"fields": ("full_name", "photo", "role")}),
        ("Réputation", {"fields": ("average_rating", "ratings_count")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Dates importantes", {"fields": ("last_login",)}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "full_name",
                    "email",
                    "phone",
                    "role",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )

    inlines = [VehicleInline]


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("id", "brand", "model", "color", "license_plate", "seats", "owner")
    list_filter = ("brand", "seats")
    search_fields = ("brand", "model", "license_plate", "owner__full_name", "owner__email")
    raw_id_fields = ("owner",)
