from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Review(models.Model):
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_given",
    )
    reviewed_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reviews_received",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["reviewed_user", "created_at"]),
            models.Index(fields=["booking"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(rating__gte=1) & models.Q(rating__lte=5),
                name="review_rating_between_1_and_5",
            ),
            models.CheckConstraint(
                condition=~models.Q(reviewer=models.F("reviewed_user")),
                name="review_no_self_review",
            ),
            models.UniqueConstraint(
                fields=["booking", "reviewer"],
                name="unique_review_per_booking_and_reviewer",
            ),
        ]

    def clean(self):
        errors = {}

        if self.reviewer_id and self.reviewed_user_id and self.reviewer_id == self.reviewed_user_id:
            errors["reviewed_user"] = "Vous ne pouvez pas laisser un avis sur vous-même."

        if self.booking_id:
            if self.booking.status != "completed":
                errors["booking"] = "Un avis ne peut être laissé qu'après une réservation terminée."

            participant_ids = {self.booking.passenger_id, self.booking.trip.driver_id}
            if self.reviewer_id and self.reviewer_id not in participant_ids:
                errors["reviewer"] = "Seuls le conducteur et le passager de cette réservation peuvent noter."
            if self.reviewed_user_id and self.reviewed_user_id not in participant_ids:
                errors["reviewed_user"] = "L'utilisateur évalué doit participer à cette réservation."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Avis #{self.pk} ({self.rating}/5) de {self.reviewer} sur {self.reviewed_user}"


class Report(models.Model):
    class Reason(models.TextChoices):
        NO_SHOW = "no_show", "Absence au départ"
        INAPPROPRIATE_BEHAVIOR = "inappropriate_behavior", "Comportement inapproprié"
        SAFETY_CONCERN = "safety_concern", "Problème de sécurité"
        PAYMENT_ISSUE = "payment_issue", "Litige lié au paiement"
        SPAM_OR_SCAM = "spam_or_scam", "Fraude ou contenu trompeur"
        OTHER = "other", "Autre motif"

    class Status(models.TextChoices):
        PENDING = "pending", "En attente"
        UNDER_REVIEW = "under_review", "En cours d'examen"
        RESOLVED = "resolved", "Résolu"
        DISMISSED = "dismissed", "Classé sans suite"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reports_submitted",
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports_received",
    )
    trip = models.ForeignKey(
        "trips.Trip",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    booking = models.ForeignKey(
        "bookings.Booking",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    reason = models.CharField(
        max_length=32,
        choices=Reason.choices,
        default=Reason.OTHER,
    )
    description = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    moderator_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"]),
            models.Index(fields=["reporter", "created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(reported_user__isnull=False)
                | models.Q(trip__isnull=False)
                | models.Q(booking__isnull=False),
                name="report_must_have_at_least_one_target",
            ),
        ]

    def clean(self):
        errors = {}

        if not any([self.reported_user_id, self.trip_id, self.booking_id]):
            errors["__all__"] = (
                "Un signalement doit cibler au moins un utilisateur, un trajet ou une réservation."
            )

        if self.reporter_id and self.reported_user_id and self.reporter_id == self.reported_user_id:
            errors["reported_user"] = "Vous ne pouvez pas vous signaler vous-même."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Signalement #{self.pk} [{self.get_reason_display()}] - {self.get_status_display()}"