from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Trip(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Ouvert"
        FULL = "full", "Complet"
        CANCELLED = "cancelled", "Annulé"
        COMPLETED = "completed", "Terminé"

    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trips_driven",
    )
    vehicle = models.ForeignKey(
        "users.Vehicle",
        on_delete=models.PROTECT,
        related_name="trips",
    )
    departure_city = models.CharField(max_length=120)
    arrival_city = models.CharField(max_length=120)
    departure_address = models.CharField(max_length=255, blank=True)
    arrival_address = models.CharField(max_length=255, blank=True)
    departure_time = models.DateTimeField()
    price_per_seat = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("1.00"))],
    )
    total_seats = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)]
    )
    available_seats = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0)]
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["departure_time"]
        indexes = [
            models.Index(fields=["departure_city", "arrival_city", "departure_time"]),
            models.Index(fields=["status", "departure_time"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(available_seats__lte=models.F("total_seats")),
                name="trip_available_seats_lte_total_seats",
            ),
            models.CheckConstraint(
                condition=models.Q(price_per_seat__gt=0),
                name="trip_price_per_seat_gt_zero",
            ),
        ]

    def clean(self):
        errors = {}

        # 1. Départ et arrivée distincts
        if (
            self.departure_city
            and self.arrival_city
            and self.departure_city.strip().lower() == self.arrival_city.strip().lower()
        ):
            errors["arrival_city"] = "La ville d'arrivée doit être différente de la ville de départ."

        # 2. Cohérence véhicule <-> conducteur et capacité du véhicule
        if self.vehicle_id and self.driver_id:
            if self.vehicle.owner_id != self.driver_id:
                errors["vehicle"] = "Le véhicule sélectionné doit appartenir au conducteur."
            if self.total_seats and self.total_seats > self.vehicle.seats:
                errors["total_seats"] = (
                    f"Le nombre de places proposées ({self.total_seats}) dépasse la capacité du véhicule ({self.vehicle.seats})."
                )

        # 3. Places disponibles <= places totales
        if (
            self.available_seats is not None
            and self.total_seats is not None
            and self.available_seats > self.total_seats
        ):
            errors["available_seats"] = (
                "Les places disponibles ne peuvent pas dépasser le nombre total de places."
            )

        # 4. Date de départ dans le futur lors de la création
        if not self.pk and self.departure_time and self.departure_time <= timezone.now():
            errors["departure_time"] = "L'heure de départ doit être située dans le futur."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.pk and self.available_seats is None and self.total_seats:
            self.available_seats = self.total_seats
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.departure_city} -> {self.arrival_city} ({self.departure_time:%Y-%m-%d %H:%M})"