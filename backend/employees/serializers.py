"""Validation and API conversion for employee and device records.
"""


import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import Employee, RegisteredDevice


User = get_user_model()


def next_employee_id():
    employee_ids = Employee.objects.values_list("employee_id", flat=True)
    suffixes = []
    for employee_id in employee_ids:
        match = re.fullmatch(r"EMP-(\d+)", employee_id or "", re.IGNORECASE)
        if match:
            suffixes.append(int(match.group(1)))
    next_number = max(suffixes, default=0) + 1
    return f"EMP-{next_number:03d}"


class EmployeeSerializer(serializers.ModelSerializer):
    employee_id = serializers.CharField(
        max_length=20,
        required=False,
        allow_blank=True,
    )
    username = serializers.CharField(
        max_length=150,
        required=False,
        write_only=True,
    )
    password = serializers.CharField(
        required=False,
        write_only=True,
        trim_whitespace=False,
    )
    confirm_password = serializers.CharField(
        required=False,
        write_only=True,
        trim_whitespace=False,
    )

    class Meta:
        model = Employee
        fields = [
            "id",
            "employee_id",
            "full_name",
            "mobile_number",
            "email",
            "department",
            "designation",
            "is_active",
            "created_at",
            "username",
            "password",
            "confirm_password",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_employee_id(self, value):
        normalized = value.strip()
        if not normalized:
            return normalized
        existing = Employee.objects.filter(
            employee_id__iexact=normalized
        )
        if self.instance is not None:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise serializers.ValidationError(
                "An employee with this employee ID already exists."
            )
        return normalized

    def validate(self, attrs):
        credential_fields = ("username", "password", "confirm_password")
        provided = [field for field in credential_fields if field in attrs]
        if provided and len(provided) != len(credential_fields):
            raise serializers.ValidationError({
                "username": (
                    "Username, password, and confirmation are required "
                    "when creating login credentials."
                )
            })
        if "username" not in attrs:
            return attrs
        if not attrs.get("mobile_number", "").strip():
            raise serializers.ValidationError({
                "mobile_number": (
                    "A mobile number is required when creating employee "
                    "login credentials."
                )
            })
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "The passwords do not match."
            })
        if User.objects.filter(username__iexact=attrs["username"]).exists():
            raise serializers.ValidationError({
                "username": "This username is already in use."
            })
        candidate = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "password": list(exc.messages)
            }) from exc
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        username = validated_data.pop("username", None)
        password = validated_data.pop("password", None)
        validated_data.pop("confirm_password", None)
        employee_id = validated_data.get("employee_id", "").strip()
        if not employee_id:
            list(
                Employee.objects.select_for_update().values_list(
                    "employee_id", flat=True
                )
            )
            employee_id = next_employee_id()
            validated_data["employee_id"] = employee_id
        employee = Employee.objects.create(**validated_data)
        if username:
            user = User.objects.create_user(
                username=username.strip(),
                email=employee.email,
                password=password,
            )
            employee.user = user
            employee.save(update_fields=["user"])
            employee_group, _ = Group.objects.get_or_create(name="Employee")
            employee_group.user_set.add(user)
        return employee


class RegisteredDeviceSerializer(serializers.ModelSerializer):

    employee_name = serializers.CharField(
        source="employee.full_name",
        read_only=True
    )

    employee_id = serializers.CharField(
        source="employee.employee_id",
        read_only=True
    )
    employee_pk = serializers.IntegerField(source="employee.id", read_only=True)

    class Meta:
        model = RegisteredDevice
        fields = "__all__"
        read_only_fields = ["id", "registered_at", "last_seen_at"]

    def validate_employee(self, employee):
        if not employee.is_active:
            raise serializers.ValidationError(
                "Devices can only be registered to active employees."
            )
        return employee
