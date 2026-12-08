from django.db import models, transaction
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView
from trips.models import Trip
from .models import Booking
from .serializers import (
    BookingCreateSerializer,
    BookingListSerializer,
    BookingStatusActionSerializer,
)


class BookingListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return BookingCreateSerializer
        return BookingListSerializer

    def get_queryset(self):
        user = self.request.user
        role = self.request.query_params.get("role")

        qs = Booking.objects.select_related("trip", "trip__driver", "passenger")

        if role == "driver":
            return qs.filter(trip__driver=user)
        if role == "passenger":
            return qs.filter(passenger=user)

        return qs.filter(models.Q(passenger=user) | models.Q(trip__driver=user))

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            trip = Trip.objects.select_for_update().get(
                pk=serializer.validated_data["trip"].pk
            )
            seats_booked = serializer.validated_data["seats_booked"]

            if trip.driver_id == request.user.id:
                raise ValidationError(
                    {"trip": "Vous ne pouvez pas réserver votre propre trajet."}
                )
            if trip.status != Trip.Status.OPEN:
                raise ValidationError(
                    {"trip": "Ce trajet n'accepte plus de réservations."}
                )
            if seats_booked > trip.available_seats:
                raise ValidationError(
                    {
                        "seats_booked": (
                            f"Seulement {trip.available_seats} place(s) disponible(s)."
                        )
                    }
                )

            booking = Booking(
                trip=trip,
                passenger=request.user,
                seats_booked=seats_booked,
                total_price=trip.price_per_seat * seats_booked,
                status=Booking.Status.PENDING,
                notes=serializer.validated_data.get("notes", ""),
            )
            booking.save()

        output = BookingCreateSerializer(booking, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)


class BookingDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BookingListSerializer
    queryset = Booking.objects.select_related("trip", "trip__driver", "passenger")

    def get_object(self):
        obj = super().get_object()
        user_id = self.request.user.id
        if obj.passenger_id != user_id and obj.trip.driver_id != user_id:
            raise PermissionDenied("Accès non autorisé à cette réservation.")
        return obj


class BookingStatusActionView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="pk",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.PATH,
                description="Identifiant de la réservation",
            )
        ],
        request=BookingStatusActionSerializer,
        responses={
            200: BookingListSerializer,
            400: OpenApiTypes.OBJECT,
            403: OpenApiTypes.OBJECT,
            404: OpenApiTypes.OBJECT,
        },
    )
    def post(self, request, pk):
        serializer = BookingStatusActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        action = serializer.validated_data["action"]

        with transaction.atomic():
            booking = (
                Booking.objects.select_for_update()
                .select_related("trip", "passenger")
                .filter(pk=pk)
                .first()
            )
            if not booking:
                return Response(
                    {"detail": "Réservation introuvable."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            trip = Trip.objects.select_for_update().get(pk=booking.trip_id)
            user_id = request.user.id
            is_driver = trip.driver_id == user_id
            is_passenger = booking.passenger_id == user_id

            if not is_driver and not is_passenger:
                raise PermissionDenied(
                    "Vous n'êtes pas autorisé à modifier cette réservation."
                )

            if action == "confirm":
                if not is_driver:
                    raise PermissionDenied(
                        "Seul le conducteur peut confirmer une réservation."
                    )
                if booking.status != Booking.Status.PENDING:
                    raise ValidationError(
                        {"status": "Seule une réservation en attente peut être confirmée."}
                    )
                if booking.seats_booked > trip.available_seats:
                    raise ValidationError(
                        {
                            "seats_booked": (
                                "Pas assez de places disponibles pour confirmer."
                            )
                        }
                    )
                trip.available_seats -= booking.seats_booked
                if trip.available_seats == 0 and trip.status == Trip.Status.OPEN:
                    trip.status = Trip.Status.FULL
                trip.save()
                booking.status = Booking.Status.CONFIRMED

            elif action == "reject":
                if not is_driver:
                    raise PermissionDenied(
                        "Seul le conducteur peut refuser une réservation."
                    )
                if booking.status == Booking.Status.CONFIRMED:
                    trip.available_seats += booking.seats_booked
                    if trip.status == Trip.Status.FULL and trip.available_seats > 0:
                        trip.status = Trip.Status.OPEN
                    trip.save()
                elif booking.status != Booking.Status.PENDING:
                    raise ValidationError(
                        {"status": "Cette réservation ne peut plus être refusée."}
                    )
                booking.status = Booking.Status.REJECTED

            elif action == "cancel":
                if booking.status in [
                    Booking.Status.CANCELLED_BY_PASSENGER,
                    Booking.Status.CANCELLED_BY_DRIVER,
                    Booking.Status.REJECTED,
                    Booking.Status.COMPLETED,
                ]:
                    raise ValidationError(
                        {"status": "Cette réservation ne peut plus être annulée."}
                    )
                if booking.status == Booking.Status.CONFIRMED:
                    trip.available_seats += booking.seats_booked
                    if trip.status == Trip.Status.FULL and trip.available_seats > 0:
                        trip.status = Trip.Status.OPEN
                    trip.save()
                booking.status = (
                    Booking.Status.CANCELLED_BY_DRIVER
                    if is_driver
                    else Booking.Status.CANCELLED_BY_PASSENGER
                )

            elif action == "complete":
                if not is_driver:
                    raise PermissionDenied(
                        "Seul le conducteur peut marquer la réservation comme terminée."
                    )
                if booking.status != Booking.Status.CONFIRMED:
                    raise ValidationError(
                        {"status": "Seule une réservation confirmée peut être terminée."}
                    )
                booking.status = Booking.Status.COMPLETED

            booking.save()

        output = BookingListSerializer(booking, context={"request": request})
        return Response(output.data, status=status.HTTP_200_OK)