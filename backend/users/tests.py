from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Vehicle

User = get_user_model()


class VehicleAPITests(APITestCase):
    def setUp(self):
        self.driver = User.objects.create_user(
            email="conducteur.vehicle@cotrajet.bj",
            phone="+2290190000401",
            full_name="Conducteur Principal",
            password="Password123!",
        )
        self.other_driver = User.objects.create_user(
            email="autre.vehicle@cotrajet.bj",
            phone="+2290190000402",
            full_name="Autre Conducteur",
            password="Password123!",
        )

        self.driver_vehicle = Vehicle.objects.create(
            owner=self.driver,
            brand="Toyota",
            model="Corolla",
            color="Gris",
            license_plate="BJ-4101-RB",
            seats=4,
        )
        self.other_vehicle = Vehicle.objects.create(
            owner=self.other_driver,
            brand="Hyundai",
            model="Tucson",
            color="Noir",
            license_plate="BJ-4102-RB",
            seats=5,
        )

        self.list_url = reverse("vehicle-list")
        self.driver_detail_url = reverse("vehicle-detail", kwargs={"pk": self.driver_vehicle.id})
        self.other_detail_url = reverse("vehicle-detail", kwargs={"pk": self.other_vehicle.id})

    def _auth_client(self, user):
        self.client.force_authenticate(user=user)

    def test_authenticated_user_can_create_vehicle_assigned_to_self(self):
        self._auth_client(self.driver)

        payload = {
            "owner": self.other_driver.id,
            "brand": "Kia",
            "model": "Sportage",
            "color": "Blanc",
            "license_plate": "BJ-4103-RB",
            "seats": 4,
        }
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["owner_id"], self.driver.id)

        created = Vehicle.objects.get(pk=response.data["id"])
        self.assertEqual(created.owner, self.driver)
        self.assertEqual(created.license_plate, "BJ-4103-RB")

    def test_create_vehicle_with_invalid_seats_returns_bad_request(self):
        self._auth_client(self.driver)

        payload = {
            "brand": "Suzuki",
            "model": "Swift",
            "color": "Rouge",
            "license_plate": "BJ-4104-RB",
            "seats": 0,
        }
        response = self.client.post(self.list_url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("seats", response.data)

    def test_list_returns_only_vehicles_owned_by_authenticated_user(self):
        self._auth_client(self.driver)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        items = (
            response.data["results"]
            if isinstance(response.data, dict) and "results" in response.data
            else response.data
        )
        ids = [item["id"] for item in items]
        self.assertIn(self.driver_vehicle.id, ids)
        self.assertNotIn(self.other_vehicle.id, ids)

    def test_other_user_cannot_retrieve_update_or_delete_vehicle(self):
        self._auth_client(self.driver)

        get_resp = self.client.get(self.other_detail_url)
        self.assertIn(
            get_resp.status_code,
            [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND],
        )

        patch_resp = self.client.patch(
            self.other_detail_url,
            {"color": "Vert"},
            format="json",
        )
        self.assertIn(
            patch_resp.status_code,
            [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND],
        )

        delete_resp = self.client.delete(self.other_detail_url)
        self.assertIn(
            delete_resp.status_code,
            [status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND],
        )

        self.other_vehicle.refresh_from_db()
        self.assertEqual(self.other_vehicle.color, "Noir")
        self.assertTrue(Vehicle.objects.filter(pk=self.other_vehicle.id).exists())

    def test_owner_can_update_and_delete_own_vehicle(self):
        self._auth_client(self.driver)

        patch_resp = self.client.patch(
            self.driver_detail_url,
            {"color": "Bleu nuit"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data["color"], "Bleu nuit")

        delete_resp = self.client.delete(self.driver_detail_url)
        self.assertEqual(delete_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Vehicle.objects.filter(pk=self.driver_vehicle.id).exists())