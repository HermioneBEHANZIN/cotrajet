from decimal import Decimal
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from bookings.models import Booking
from trips.models import Trip
from users.models import Vehicle
from .models import Report, Review

User = get_user_model()


class ModerationWorkflowTests(APITestCase):
    def setUp(self):
        self.driver = User.objects.create_user(
            email="conducteur.mod@cotrajet.bj",
            phone="+2290190000201",
            full_name="Conducteur Mod",
            password="Password123!",
        )
        self.passenger = User.objects.create_user(
            email="passager.mod@cotrajet.bj",
            phone="+2290190000202",
            full_name="Passager Mod",
            password="Password123!",
        )
        self.outsider = User.objects.create_user(
            email="tiers.mod@cotrajet.bj",
            phone="+2290190000203",
            full_name="Tiers Mod",
            password="Password123!",
        )

        self.vehicle = Vehicle.objects.create(
            owner=self.driver,
            brand="Toyota",
            model="Yaris",
            color="Blanc",
            license_plate="BJ-4410-AZ",
            seats=4,
        )

        self.trip = Trip.objects.create(
            driver=self.driver,
            vehicle=self.vehicle,
            departure_city="Cotonou",
            arrival_city="Calavi",
            departure_time=timezone.now() + timezone.timedelta(days=1),
            price_per_seat=Decimal("1000.00"),
            total_seats=3,
            available_seats=2,
            status=Trip.Status.OPEN,
        )

        self.completed_booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.passenger,
            seats_booked=1,
            total_price=Decimal("1000.00"),
            status=Booking.Status.COMPLETED,
        )

        self.pending_booking = Booking.objects.create(
            trip=self.trip,
            passenger=self.outsider,
            seats_booked=1,
            total_price=Decimal("1000.00"),
            status=Booking.Status.PENDING,
        )

        self.reviews_url = reverse("review-list-create")
        self.reports_url = reverse("report-list-create")

    def _auth_client(self, user):
        self.client.force_authenticate(user=user)

    def test_passenger_can_review_driver_after_completed_booking(self):
        self._auth_client(self.passenger)

        response = self.client.post(
            self.reviews_url,
            {
                "booking": self.completed_booking.id,
                "reviewed_user": self.driver.id,
                "rating": 5,
                "comment": "Trajet ponctuel et conduite agréable.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["reviewer"], self.passenger.id)
        self.assertEqual(response.data["reviewed_user"], self.driver.id)
        self.assertEqual(response.data["rating"], 5)
        self.assertEqual(Review.objects.count(), 1)

    def test_cannot_review_non_completed_booking(self):
        self._auth_client(self.outsider)

        response = self.client.post(
            self.reviews_url,
            {
                "booking": self.pending_booking.id,
                "reviewed_user": self.driver.id,
                "rating": 4,
                "comment": "Pas encore terminé.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Review.objects.count(), 0)

    def test_cannot_submit_duplicate_review_for_same_booking(self):
        Review.objects.create(
            booking=self.completed_booking,
            reviewer=self.passenger,
            reviewed_user=self.driver,
            rating=5,
            comment="Premier avis.",
        )

        self._auth_client(self.passenger)
        response = self.client.post(
            self.reviews_url,
            {
                "booking": self.completed_booking.id,
                "reviewed_user": self.driver.id,
                "rating": 4,
                "comment": "Deuxième avis.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Review.objects.count(), 1)

    def test_user_can_create_report_and_list_own_reports(self):
        self._auth_client(self.passenger)

        create_response = self.client.post(
            self.reports_url,
            {
                "reported_user": self.driver.id,
                "trip": self.trip.id,
                "booking": self.completed_booking.id,
                "reason": Report.Reason.SAFETY_CONCERN,
                "description": "Dépassement imprudent sur la voie.",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["reporter"], self.passenger.id)
        self.assertEqual(create_response.data["status"], Report.Status.PENDING)

        # Un autre utilisateur non-staff ne doit pas voir le signalement du passager
        self._auth_client(self.outsider)
        list_response = self.client.get(self.reports_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 0)

    def test_report_without_target_is_rejected(self):
        self._auth_client(self.passenger)

        response = self.client.post(
            self.reports_url,
            {
                "reason": Report.Reason.OTHER,
                "description": "Signalement sans cible.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Report.objects.count(), 0)