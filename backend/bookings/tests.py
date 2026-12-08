from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from trips.models import Trip
from users.models import Vehicle
from .models import Booking

User = get_user_model()


class BookingWorkflowTests(APITestCase):
    def setUp(self):
        self.driver = User.objects.create_user(
            email="conducteur.test@cotrajet.bj",
            phone="+2290190000101",
            full_name="Conducteur Test",
            password="Password123!",
        )
        self.passenger = User.objects.create_user(
            email="passager.test@cotrajet.bj",
            phone="+2290190000102",
            full_name="Passager Test",
            password="Password123!",
        )
        self.outsider = User.objects.create_user(
            email="tiers.test@cotrajet.bj",
            phone="+2290190000103",
            full_name="Tiers Test",
            password="Password123!",
        )

        self.vehicle = Vehicle.objects.create(
            owner=self.driver,
            brand="Toyota",
            model="Corolla",
            color="Gris",
            license_plate="BJ-9901-RB",
            seats=4,
        )

        self.trip = Trip.objects.create(
            driver=self.driver,
            vehicle=self.vehicle,
            departure_city="Cotonou",
            arrival_city="Porto-Novo",
            departure_time=timezone.now() + timezone.timedelta(days=2),
            price_per_seat=Decimal("1500.00"),
            total_seats=3,
            available_seats=3,
            status=Trip.Status.OPEN,
        )

        self.list_create_url = reverse("booking-list-create")

    def test_cancelling_confirmed_booking_restores_seats_and_reopens_full_trip(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=2,
            total_price=Decimal("3000.00"),
            status=Booking.Status.CONFIRMED,
        )

        self.trip.available_seats = 0
        self.trip.status = Trip.Status.FULL
        self.trip.save(update_fields=["available_seats", "status"])

        self._auth_client(self.passenger)
        action_url = reverse("booking-action", kwargs={"pk": booking.id})
        response = self.client.post(action_url, {"action": "cancel"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        booking.refresh_from_db()
        self.assertEqual(booking.status, "cancelled_by_passenger")

        self.trip.refresh_from_db()
        self.assertEqual(self.trip.available_seats, 2)
        self.assertEqual(self.trip.status, Trip.Status.OPEN)

    def test_driver_reject_pending_booking_keeps_available_seats_unchanged(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=2,
            total_price=Decimal("3000.00"),
            status=Booking.Status.PENDING,
        )

        self._auth_client(self.driver)
        action_url = reverse("booking-action", kwargs={"pk": booking.id})
        response = self.client.post(action_url, {"action": "reject"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "rejected")

        booking.refresh_from_db()
        self.assertEqual(booking.status, "rejected")

        self.trip.refresh_from_db()
        self.assertEqual(self.trip.available_seats, 3)
        self.assertEqual(self.trip.status, Trip.Status.OPEN)

    def _auth_client(self, user):
        self.client.force_authenticate(user=user)

    def test_passenger_can_create_pending_booking_without_decrementing_seats(self):
        self._auth_client(self.passenger)

        response = self.client.post(
            self.list_create_url,
            {"trip": self.trip.id, "seats_booked": 2, "notes": "Bagage cabine"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Booking.Status.PENDING)
        self.assertEqual(Decimal(str(response.data["total_price"])), Decimal("3000.00"))

        self.trip.refresh_from_db()
        self.assertEqual(self.trip.available_seats, 3)

    def test_driver_confirm_booking_decrements_available_seats(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=2,
            total_price=Decimal("3000.00"),
            status=Booking.Status.PENDING,
        )

        self._auth_client(self.driver)
        action_url = reverse("booking-action", kwargs={"pk": booking.id})
        response = self.client.post(action_url, {"action": "confirm"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], Booking.Status.CONFIRMED)

        self.trip.refresh_from_db()
        self.assertEqual(self.trip.available_seats, 1)
        self.assertEqual(self.trip.status, Trip.Status.OPEN)

    def test_confirming_last_seats_marks_trip_as_full(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=3,
            total_price=Decimal("4500.00"),
            status=Booking.Status.PENDING,
        )

        self._auth_client(self.driver)
        action_url = reverse("booking-action", kwargs={"pk": booking.id})
        response = self.client.post(action_url, {"action": "confirm"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.available_seats, 0)
        self.assertEqual(self.trip.status, Trip.Status.FULL)

    def test_passenger_cannot_confirm_own_booking(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=1,
            total_price=Decimal("1500.00"),
            status=Booking.Status.PENDING,
        )

        self._auth_client(self.passenger)
        action_url = reverse("booking-action", kwargs={"pk": booking.id})
        response = self.client.post(action_url, {"action": "confirm"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.PENDING)

    def test_outsider_cannot_view_or_act_on_booking(self):
        booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=1,
            total_price=Decimal("1500.00"),
            status=Booking.Status.PENDING,
        )

        self._auth_client(self.outsider)
        detail_url = reverse("booking-detail", kwargs={"pk": booking.id})
        action_url = reverse("booking-action", kwargs={"pk": booking.id})

        self.assertEqual(self.client.get(detail_url).status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post(action_url, {"action": "confirm"}, format="json").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_driver_cannot_book_own_trip(self):
        self._auth_client(self.driver)

        response = self.client.post(
            self.list_create_url,
            {"trip": self.trip.id, "seats_booked": 1},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)