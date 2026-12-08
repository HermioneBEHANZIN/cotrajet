from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers
from users.models import Vehicle
from .models import Trip


class TripListSerializer(serializers.ModelSerializer):
    driver_name = serializers.CharField(source="driver.get_full_name", read_only=True)
    vehicle_summary = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            "id",
            "driver",
            "driver_name",
            "vehicle",
            "vehicle_summary",
            "departure_city",
            "arrival_city",
            "departure_time",
            "price_per_seat",
            "total_seats",
            "available_seats",
            "status",
        ]

    @extend_schema_field(OpenApiTypes.STR)
    def get_vehicle_summary(self, obj) -> str:
        return f"{obj.vehicle.brand} {obj.vehicle.model} ({obj.vehicle.color})"


class TripDetailSerializer(serializers.ModelSerializer):
    driver = serializers.PrimaryKeyRelatedField(read_only=True)
    driver_name = serializers.CharField(source="driver.get_full_name", read_only=True)
    vehicle = serializers.PrimaryKeyRelatedField(queryset=Vehicle.objects.all())
    available_seats = serializers.IntegerField(required=False)

    class Meta:
        model = Trip
        fields = [
            "id",
            "driver",
            "driver_name",
            "vehicle",
            "departure_city",
            "arrival_city",
            "departure_address",
            "arrival_address",
            "departure_time",
            "price_per_seat",
            "total_seats",
            "available_seats",
            "status",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "driver", "driver_name", "created_at", "updated_at"]

    def validate_vehicle(self, vehicle):
        request = self.context.get("request")
        if request and vehicle.owner_id != request.user.id:
            raise serializers.ValidationError(
                "Ce véhicule n'appartient pas à votre compte."
            )
        return vehicle

    def validate(self, attrs):
        departure_city = attrs.get(
            "departure_city", getattr(self.instance, "departure_city", None)
        )
        arrival_city = attrs.get(
            "arrival_city", getattr(self.instance, "arrival_city", None)
        )
        vehicle = attrs.get("vehicle", getattr(self.instance, "vehicle", None))
        total_seats = attrs.get(
            "total_seats", getattr(self.instance, "total_seats", None)
        )
        available_seats = attrs.get(
            "available_seats", getattr(self.instance, "available_seats", None)
        )
        departure_time = attrs.get(
            "departure_time", getattr(self.instance, "departure_time", None)
        )

        if (
            departure_city
            and arrival_city
            and departure_city.strip().lower() == arrival_city.strip().lower()
        ):
            raise serializers.ValidationError(
                {"arrival_city": "La ville d'arrivée doit être différente de la ville de départ."}
            )

        if vehicle and total_seats is not None and total_seats > vehicle.seats:
            raise serializers.ValidationError(
                {
                    "total_seats": (
                        f"Le nombre de places ({total_seats}) dépasse la capacité "
                        f"du véhicule ({vehicle.seats})."
                    )
                }
            )

        if available_seats is not None and total_seats is not None:
            if available_seats > total_seats:
                raise serializers.ValidationError(
                    {
                        "available_seats": (
                            "Les places disponibles ne peuvent pas dépasser le total de places."
                        )
                    }
                )

        if self.instance is None and departure_time and departure_time <= timezone.now():
            raise serializers.ValidationError(
                {"departure_time": "La date de départ doit être dans le futur."}
            )

        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        validated_data["driver"] = request.user
        if "available_seats" not in validated_data:
            validated_data["available_seats"] = validated_data["total_seats"]
        return super().create(validated_data)