from django.contrib import admin
from .models import Trip


@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "departure_city",
        "arrival_city",
        "driver",
        "vehicle",
        "departure_time",
        "price_per_seat",
        "available_seats",
        "total_seats",
        "status",
    )
    list_filter = ("status", "departure_city", "arrival_city")
    search_fields = ("departure_city", "arrival_city", "driver__email", "vehicle__license_plate")