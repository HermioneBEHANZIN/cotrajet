from rest_framework import serializers
from bookings.models import Booking
from .models import Report, Review


class ReviewSerializer(serializers.ModelSerializer):
    reviewer_name = serializers.CharField(
        source="reviewer.get_full_name", read_only=True
    )
    reviewed_user_name = serializers.CharField(
        source="reviewed_user.get_full_name", read_only=True
    )

    class Meta:
        model = Review
        fields = [
            "id",
            "booking",
            "reviewer",
            "reviewer_name",
            "reviewed_user",
            "reviewed_user_name",
            "rating",
            "comment",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "reviewer",
            "reviewer_name",
            "reviewed_user_name",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        reviewer = request.user if request else None
        booking = attrs.get("booking")
        reviewed_user = attrs.get("reviewed_user")

        if booking:
            if booking.status != Booking.Status.COMPLETED:
                raise serializers.ValidationError(
                    {
                        "booking": (
                            "Vous ne pouvez laisser un avis que sur une réservation terminée."
                        )
                    }
                )

            participant_ids = {booking.passenger_id, booking.trip.driver_id}
            if reviewer and reviewer.id not in participant_ids:
                raise serializers.ValidationError(
                    {
                        "booking": (
                            "Vous devez avoir participé à cette réservation pour la noter."
                        )
                    }
                )

            if reviewed_user and reviewed_user.id not in participant_ids:
                raise serializers.ValidationError(
                    {
                        "reviewed_user": (
                            "L'utilisateur évalué doit participer à cette réservation."
                        )
                    }
                )

        if reviewer and reviewed_user and reviewer.id == reviewed_user.id:
            raise serializers.ValidationError(
                {"reviewed_user": "Vous ne pouvez pas vous attribuer un avis à vous-même."}
            )

        if reviewer and booking:
            already_reviewed = Review.objects.filter(
                booking=booking, reviewer=reviewer
            ).exists()
            if already_reviewed:
                raise serializers.ValidationError(
                    {"booking": "Vous avez déjà publié un avis pour cette réservation."}
                )

        return attrs


class ReportSerializer(serializers.ModelSerializer):
    reporter_name = serializers.CharField(
        source="reporter.get_full_name", read_only=True
    )

    class Meta:
        model = Report
        fields = [
            "id",
            "reporter",
            "reporter_name",
            "reported_user",
            "trip",
            "booking",
            "reason",
            "description",
            "status",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "reporter",
            "reporter_name",
            "status",
            "created_at",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        reporter = request.user if request else None

        reported_user = attrs.get("reported_user")
        trip = attrs.get("trip")
        booking = attrs.get("booking")

        if not any([reported_user, trip, booking]):
            raise serializers.ValidationError(
                "Précisez au moins une cible : utilisateur signalé, trajet ou réservation."
            )

        if reporter and reported_user and reporter.id == reported_user.id:
            raise serializers.ValidationError(
                {"reported_user": "Vous ne pouvez pas vous signaler vous-même."}
            )

        return attrs