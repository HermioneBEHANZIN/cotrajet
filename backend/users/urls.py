from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    LoginView,
    MeView,
    RegisterView,
    VehicleDetailView,
    VehicleListCreateView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="auth-refresh"),
    path("users/me/", MeView.as_view(), name="users-me"),
    path("users/vehicles/", VehicleListCreateView.as_view(), name="vehicle-list-create"),
    path("users/vehicles/<int:pk>/", VehicleDetailView.as_view(), name="vehicle-detail"),
]
