"""Serializers for profile, registration, password, and audit data.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)

from employees.models import Employee

from .models import AuditLog


User = get_user_model()


class ProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "email"]
        read_only_fields = ["username"]

    def validate_email(self, value):
        normalized = value.strip()
        if normalized and User.objects.exclude(pk=self.instance.pk).filter(
            email__iexact=normalized
        ).exists():
            raise serializers.ValidationError(
                "An account with this email address already exists."
            )
        return normalized


class PasswordChangeSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        try:
            validate_password(value, self.context["request"].user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(list(exc.messages)) from exc
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "The passwords do not match."
            })
        if attrs["new_password"] == attrs["current_password"]:
            raise serializers.ValidationError({
                "new_password": "Choose a password different from the current password."
            })
        return attrs

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        for token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=token)
        return user


class EmployeeRegistrationSerializer(serializers.Serializer):
    employee_id = serializers.CharField(max_length=20)
    email = serializers.EmailField()
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "The passwords do not match."
            })
        if User.objects.filter(username__iexact=attrs["username"]).exists():
            raise serializers.ValidationError({
                "username": "This username is already in use."
            })
        user = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "password": list(exc.messages)
            }) from exc
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        employee = (
            Employee.objects.select_for_update()
            .filter(
                employee_id__iexact=validated_data["employee_id"].strip(),
                email__iexact=validated_data["email"].strip(),
                is_active=True,
                user__isnull=True,
            )
            .first()
        )
        if employee is None:
            raise serializers.ValidationError({
                "non_field_errors": (
                    "Registration details could not be matched to an active "
                    "employee. Ask an administrator to verify your roster record."
                )
            })

        user = User.objects.create_user(
            username=validated_data["username"].strip(),
            email=employee.email,
            password=validated_data["password"],
        )
        employee.user = user
        employee.save(update_fields=["user"])
        employee_group, _ = Group.objects.get_or_create(name="Employee")
        employee_group.user_set.add(user)
        AuditLog.objects.create(
            actor=user,
            action=AuditLog.Action.REGISTER,
            entity_type="User",
            entity_id=str(user.pk),
            description="Employee self-registration.",
            changes=[],
        )
        return user


class AdminRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({
                "confirm_password": "The passwords do not match."
            })
        if User.objects.filter(username__iexact=attrs["username"]).exists():
            raise serializers.ValidationError({
                "username": "This username is already in use."
            })
        if User.objects.filter(email__iexact=attrs["email"]).exists():
            raise serializers.ValidationError({
                "email": "An account with this email address already exists."
            })
        user = User(username=attrs["username"], email=attrs["email"])
        try:
            validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({
                "password": list(exc.messages)
            }) from exc
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data["username"].strip(),
            email=validated_data["email"].strip(),
            password=validated_data["password"],
            is_staff=True,
        )
        admin_group, _ = Group.objects.get_or_create(name="Admin")
        admin_group.user_set.add(user)
        AuditLog.objects.create(
            actor=user,
            action=AuditLog.Action.REGISTER,
            entity_type="User",
            entity_id=str(user.pk),
            description="First administrator self-registration.",
            changes=[],
        )
        return user


class AuditLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(
        source="actor.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_username",
            "action",
            "entity_type",
            "entity_id",
            "description",
            "changes",
            "created_at",
        ]
        read_only_fields = fields
