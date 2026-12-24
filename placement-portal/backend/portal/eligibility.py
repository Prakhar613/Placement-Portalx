"""The core business rule, defined ONCE.

Each rule pairs a Python check (to tell a student why they are not eligible)
with the matching Django Q object (so the database filters students for HR).
"""
from django.db.models import Q

from .models import Application, Student


def _rules(drive, policy):
    """Yield (python_check, database_filter, failure_message)."""
    min_cgpa = max(drive.min_cgpa, policy.min_cgpa)
    max_backlogs = min(drive.max_backlogs, policy.max_backlogs)
    branches = drive.branches

    yield (lambda s: s.verified, Q(verified=True),
           "Your academic details are not verified by the TPO yet")
    yield (lambda s: s.cgpa is not None and s.cgpa >= min_cgpa, Q(cgpa__gte=min_cgpa),
           f"Minimum CGPA required is {min_cgpa}")
    yield (lambda s: s.backlogs is not None and s.backlogs <= max_backlogs,
           Q(backlogs__lte=max_backlogs), f"At most {max_backlogs} active backlog(s) allowed")
    yield (lambda s: s.branch in branches, Q(branch__in=branches),
           f"Open only to: {', '.join(branches)}")
    if drive.passing_year:
        yield (lambda s: s.passing_year == drive.passing_year,
               Q(passing_year=drive.passing_year), f"Only the {drive.passing_year} batch can apply")
    if not policy.allow_placed:
        placed = Application.objects.filter(status="selected").values("student_id")
        yield (lambda s: not s.placed, ~Q(id__in=placed), "You are already placed")


def ineligibility_reasons(student, drive, policy):
    return [message for check, _, message in _rules(drive, policy) if not check(student)]


def eligible_students(drive, policy):
    condition = Q()
    for _, query, _ in _rules(drive, policy):
        condition &= query
    return Student.objects.filter(condition).order_by("-cgpa", "name")
