from django.urls import path
from .views import BookingDetailView, BookingListCreateView, BookingStatusActionView

urlpatterns = [
    path("", BookingListCreateView.as_view(), name="booking-list-create"),
    path("<int:pk>/", BookingDetailView.as_view(), name="booking-detail"),
    path("<int:pk>/action/", BookingStatusActionView.as_view(), name="booking-action"),
]