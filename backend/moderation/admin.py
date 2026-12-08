from django.contrib import admin
from .models import Report, Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "reviewer", "reviewed_user", "rating", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("reviewer__email", "reviewed_user__email", "comment")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("id", "reason", "status", "reporter", "reported_user", "trip", "booking", "created_at")
    list_filter = ("reason", "status", "created_at")
    search_fields = ("reporter__email", "reported_user__email", "description")