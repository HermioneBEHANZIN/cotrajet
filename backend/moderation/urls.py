from django.urls import path
from .views import ReportListCreateView, ReviewListCreateView

urlpatterns = [
    path("reviews/", ReviewListCreateView.as_view(), name="review-list-create"),
    path("reports/", ReportListCreateView.as_view(), name="report-list-create"),
]