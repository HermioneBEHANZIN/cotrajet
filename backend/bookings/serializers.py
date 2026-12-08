from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from trips.models import Trip
from .models import Booking


class BookingListSerializer(serializers.ModelSerializer):
    trip_summary = serializers.SerializerMethodField()
    passenger_name = serializers.CharField(
        source="passenger.get_full_name", read_only=True
    )

    class Meta:
        model = Booking
        fields = [
            "id",
            "trip",
            "trip_summary",
            "passenger",
            "passenger_name",
            "seats_booked",
            "total_price",
            "status",
            "created_at",
        ]

    @extend_schema_field(OpenApiTypes.STR)
    def get_trip_summary(self, obj) -> str:
        return (
            f"{obj.trip.departure_city} -> {obj.trip.arrival_city} "
            f"({obj.trip.departure_time:%Y-%m-%d %H:%M})"
        )


class BookingCreateSerializer(serializers.ModelSerializer):
    trip = serializers.PrimaryKeyRelatedField(queryset=Trip.objects.all())
    passenger = serializers.PrimaryKeyRelatedField(read_only=True)
    total_price = serializers.DecimalField(
        max_digits=10, decimal_places=2, read_only=True
    )
    status = serializers.CharField(read_only=True)

    class Meta:
        model = Booking
        fields = [
            "id",
            "trip",
            "passenger",
            "seats_booked",
            "total_price",
            "status",
            "notes",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "passenger",
            "total_price",
            "status",
            "created_at",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        trip = attrs.get("trip")
        seats_booked = attrs.get("seats_booked", 1)

        if request and trip and trip.driver_id == request.user.id:
            raise serializers.ValidationError(
                {"trip": "Vous ne pouvez pas réserver votre propre trajet."}
            )

        if trip and trip.status != Trip.Status.OPEN:
            raise serializers.ValidationError(
                {"trip": "Ce trajet n'accepte plus de réservations."}
            )

        if trip and seats_booked > trip.available_seats:
            raise serializers.ValidationError(
                {
                    "seats_booked": (
                        f"Seulement {trip.available_seats} place(s) disponible(s)."
                    )
                }
            )

        if request and trip:
            has_active = Booking.objects.filter(
                trip=trip,
                passenger=request.user,
            ).exclude(
                status__in=[
                    Booking.Status.CANCELLED_BY_PASSENGER,
                    Booking.Status.CANCELLED_BY_DRIVER,
                    Booking.Status.REJECTED,
                ]
            ).exists()
            if has_active:
                raise serializers.ValidationError(
                    {"trip": "Vous avez déjà une réservation active sur ce trajet."}
                )

        return attrs


class BookingStatusActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(
        choices=["confirm", "reject", "cancel", "complete"]
    )