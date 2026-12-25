"""Creates absent attendance rows for scheduled days with no record.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_date

from attendance.models import Attendance
from attendance.policies import is_scheduled_workday
from employees.models import Employee


class Command(BaseCommand):
    help = "Create absent attendance summaries for a completed scheduled workday."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            help="Completed local date to process (defaults to yesterday).",
        )

    def handle(self, *args, **options):
        today = timezone.localdate()
        workday = parse_date(options["date"]) if options["date"] else today - timedelta(days=1)
        if workday is None:
            raise CommandError("--date must use YYYY-MM-DD.")
        if workday >= today:
            raise CommandError("Only completed dates before today can be marked absent.")
        if not is_scheduled_workday(workday):
            self.stdout.write(
                self.style.WARNING(
                    f"{workday.isoformat()} is not a scheduled workday."
                )
            )
            return

        created = 0
        for employee in Employee.objects.filter(is_active=True).only(
            "id", "created_at"
        ):
            if timezone.localdate(employee.created_at) > workday:
                continue
            _, was_created = Attendance.objects.get_or_create(
                employee=employee,
                date=workday,
                defaults={"status": Attendance.Status.ABSENT},
            )
            created += int(was_created)

        self.stdout.write(
            self.style.SUCCESS(
                f"Created {created} absent attendance records for "
                f"{workday.isoformat()}."
            )
        )
