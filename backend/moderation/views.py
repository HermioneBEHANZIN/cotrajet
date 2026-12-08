from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError as DRFValidationError
from .models import Report, Review
from .serializers import ReportSerializer, ReviewSerializer


class ReviewListCreateView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Review.objects.select_related(
            "booking", "booking__trip", "reviewer", "reviewed_user"
        )
        reviewed_user_id = self.request.query_params.get("user")
        if reviewed_user_id:
            qs = qs.filter(reviewed_user_id=reviewed_user_id)
        return qs

    def perform_create(self, serializer):
        try:
            serializer.save(reviewer=self.request.user)
        except DjangoValidationError as exc:
            raise DRFValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            )


class ReportListCreateView(generics.ListCreateAPIView):
    serializer_class = ReportSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Report.objects.select_related(
            "reporter", "reported_user", "trip", "booking"
        )
        if user.is_staff or user.is_superuser:
            return qs
        return qs.filter(reporter=user)

    def perform_create(self, serializer):
        try:
            serializer.save(reporter=self.request.user)
        except DjangoValidationError as exc:
            raise DRFValidationError(
                exc.message_dict if hasattr(exc, "message_dict") else exc.messages
            )