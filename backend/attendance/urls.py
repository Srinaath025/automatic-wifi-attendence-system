#Registers attendance API routes.

from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import (
    AttendanceSessionReasonView,
    AttendanceSessionViewSet,
    AttendanceViewSet,
)

router = DefaultRouter()

router.register("attendance", AttendanceViewSet, basename="attendance")
router.register("sessions", AttendanceSessionViewSet, basename="session")

urlpatterns = [
    path(
        "sessions/<int:pk>/reason/",
        AttendanceSessionReasonView.as_view(),
        name="session-reason",
    ),
] + router.urls
