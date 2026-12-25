"""AuditedModelViewSet that records create, update, and delete actions.
"""

from django.db import transaction

from .models import AuditLog


class AuditedModelViewSet:
    @transaction.atomic
    def perform_create(self, serializer):
        instance = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action=AuditLog.Action.CREATE,
            entity_type=instance._meta.verbose_name.title(),
            entity_id=str(instance.pk),
            description="Created a record.",
            changes=sorted(serializer.validated_data.keys()),
        )

    @transaction.atomic
    def perform_update(self, serializer):
        changes = sorted(serializer.validated_data.keys())
        instance = serializer.save()
        AuditLog.objects.create(
            actor=self.request.user,
            action=AuditLog.Action.UPDATE,
            entity_type=instance._meta.verbose_name.title(),
            entity_id=str(instance.pk),
            description="Updated a record.",
            changes=changes,
        )

    @transaction.atomic
    def perform_destroy(self, instance):
        entity_type = instance._meta.verbose_name.title()
        entity_id = str(instance.pk)
        AuditLog.objects.create(
            actor=self.request.user,
            action=AuditLog.Action.DELETE,
            entity_type=entity_type,
            entity_id=entity_id,
            description="Deleted a record.",
        )
        instance.delete()
