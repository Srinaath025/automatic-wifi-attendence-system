"""CRUD endpoints for employees and registered devices.
"""


from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from core.audit import AuditedModelViewSet
from core.permissions import IsAdminOrManager
from .models import Employee, RegisteredDevice
from .serializers import (
    EmployeeSerializer,
    RegisteredDeviceSerializer,
    next_employee_id,
)


class EmployeeViewSet(AuditedModelViewSet, viewsets.ModelViewSet):
    queryset = Employee.objects.all().order_by("employee_id")
    serializer_class = EmployeeSerializer
    permission_classes = [IsAdminOrManager]
    search_fields = [
        "employee_id",
        "full_name",
        "mobile_number",
        "email",
        "department",
        "designation",
    ]
    ordering_fields = ["employee_id", "full_name", "department", "created_at"]

    @action(detail=False, methods=["get"], url_path="next-id")
    def next_id(self, request):
        return Response({"employee_id": next_employee_id()})

    def get_queryset(self):
        queryset = super().get_queryset()
        is_active = self.request.query_params.get("is_active")
        department = self.request.query_params.get("department")
        if is_active in {"true", "false"}:
            queryset = queryset.filter(is_active=(is_active == "true"))
        if department:
            queryset = queryset.filter(department=department)
        return queryset


class RegisteredDeviceViewSet(AuditedModelViewSet, viewsets.ModelViewSet):
    queryset = RegisteredDevice.objects.select_related(
        "employee"
    ).all()
    serializer_class = RegisteredDeviceSerializer
    permission_classes = [IsAdminOrManager]
    search_fields = [
        "device_identifier",
        "device_name",
        "employee__employee_id",
        "employee__full_name",
    ]
    ordering_fields = ["registered_at", "last_seen_at", "device_name"]

    def get_queryset(self):
        queryset = super().get_queryset()
        is_active = self.request.query_params.get("is_active")
        employee = self.request.query_params.get("employee")
        if is_active in {"true", "false"}:
            queryset = queryset.filter(is_active=(is_active == "true"))
        if employee:
            queryset = queryset.filter(employee__employee_id=employee)
        return queryset
