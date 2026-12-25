"""Registers employee and device API routes.
"""


from rest_framework.routers import DefaultRouter
from .views import EmployeeViewSet, RegisteredDeviceViewSet

router = DefaultRouter()

router.register("employees", EmployeeViewSet, basename="employee")
router.register("devices", RegisteredDeviceViewSet, basename="device")

urlpatterns = router.urls
