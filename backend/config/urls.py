#Top-level URL router that mounts authentication and application APIs.

from django.contrib import admin
from django.urls import path, include

from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView
)

from core.authentication import EmployeeMobileTokenSerializer
from core.views import LogoutView


class EmployeeMobileTokenView(TokenObtainPairView):
    serializer_class = EmployeeMobileTokenSerializer

urlpatterns = [
    path("admin/", admin.site.urls),

    # JWT Authentication
    path("api/token/", EmployeeMobileTokenView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("api/logout/", LogoutView.as_view(), name="logout"),

    # Application APIs
    path("api/", include("employees.urls")),
    path("api/", include("attendance.urls")),
    path("api/wifi/", include("wifi_integration.urls")),
    path("api/", include("core.urls")),
]