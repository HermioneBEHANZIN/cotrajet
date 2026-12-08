from datetime import datetime, time
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from .models import Trip
from .serializers import TripDetailSerializer, TripListSerializer


class TripListCreateView(generics.ListCreateAPIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return TripDetailSerializer
        return TripListSerializer

    def get_queryset(self):
        queryset = Trip.objects.select_related("driver", "vehicle")

        # Par défaut sur la liste publique, on affiche les trajets ouverts
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)
        elif self.request.method == "GET":
            queryset = queryset.filter(status=Trip.Status.OPEN)

        departure_city = self.request.query_params.get("departure_city")
        if departure_city:
            queryset = queryset.filter(departure_city__icontains=departure_city.strip())

        arrival_city = self.request.query_params.get("arrival_city")
        if arrival_city:
            queryset = queryset.filter(arrival_city__icontains=arrival_city.strip())

        min_seats = self.request.query_params.get("min_seats")
        if min_seats:
            try:
                seats_int = int(min_seats)
                queryset = queryset.filter(available_seats__gte=seats_int)
            except ValueError:
                pass

        date_str = self.request.query_params.get("date")
        if date_str:
            try:
                parsed_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                tz = timezone.get_current_timezone()
                start_dt = timezone.make_aware(
                    datetime.combine(parsed_date, time.min), tz
                )
                end_dt = timezone.make_aware(
                    datetime.combine(parsed_date, time.max), tz
                )
                queryset = queryset.filter(departure_time__range=(start_dt, end_dt))
            except ValueError:
                pass

        return queryset

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        trip = serializer.save()
        output = TripDetailSerializer(trip, context={"request": request})
        return Response(output.data, status=status.HTTP_201_CREATED)


class TripDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = TripDetailSerializer
    queryset = Trip.objects.select_related("driver", "vehicle")

    def get_permissions(self):
        if self.request.method in permissions.SAFE_METHODS:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def _assert_driver(self, trip):
        if trip.driver_id != self.request.user.id:
            raise PermissionDenied(
                "Seul le conducteur de ce trajet peut le modifier ou le supprimer."
            )

    def update(self, request, *args, **kwargs):
        trip = self.get_object()
        self._assert_driver(trip)
        return super().update(request, *args, **kwargs)

    def partial_update(self, request, *args, **kwargs):
        trip = self.get_object()
        self._assert_driver(trip)
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        trip = self.get_object()
        self._assert_driver(trip)
        return super().destroy(request, *args, **kwargs)