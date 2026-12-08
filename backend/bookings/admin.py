from django.contrib import admin
from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "trip",
        "passenger",
        "seats_booked",
        "total_price",
        "status",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = (
        "passenger__email",
        "trip__departure_city",
        "trip__arrival_city",
    )