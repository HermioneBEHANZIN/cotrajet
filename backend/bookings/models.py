from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        CONFIRMED = "confirmed", "Confirmée"
        CANCELLED_BY_PASSENGER = "cancelled_by_passenger", "Annulée par le passager"
        CANCELLED_BY_DRIVER = "cancelled_by_driver", "Annulée par le conducteur"
        REJECTED = "rejected", "Refusée"
        COMPLETED = "completed", "Terminée"

    trip = models.ForeignKey(
        "trips.Trip",
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    passenger = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="bookings",
    )
    seats_booked = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.PENDING,
    )
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["trip", "status"]),
            models.Index(fields=["passenger", "status"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(seats_booked__gte=1),
                name="booking_seats_booked_gte_one",
            ),
            models.UniqueConstraint(
                fields=["trip", "passenger"],
                condition=~models.Q(
                    status__in=[
                        "cancelled_by_passenger",
                        "cancelled_by_driver",
                        "rejected",
                    ]
                ),
                name="unique_active_booking_per_passenger_trip",
            ),
        ]

    def clean(self):
        errors = {}

        # 1. Un conducteur ne peut pas réserver son propre trajet
        if self.trip_id and self.passenger_id and self.trip.driver_id == self.passenger_id:
            errors["passenger"] = "Vous ne pouvez pas réserver votre propre trajet."

        # 2. Le trajet doit être ouvert lors de la création
        if not self.pk and self.trip_id and self.trip.status != "open":
            errors["trip"] = "Ce trajet n'accepte plus de réservations."

        # 3. Vérification des places disponibles sur le trajet
        if self.trip_id and self.seats_booked:
            if not self.pk and self.seats_booked > self.trip.available_seats:
                errors["seats_booked"] = (
                    f"Seulement {self.trip.available_seats} place(s) disponible(s) sur ce trajet."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        # Calcul automatique du prix total si non renseigné ou à la création
        if self.trip_id and self.seats_booked and self.total_price is None:
            self.total_price = self.trip.price_per_seat * self.seats_booked
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Réservation #{self.pk} - {self.passenger} sur {self.trip} ({self.status})"