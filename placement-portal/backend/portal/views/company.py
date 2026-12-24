import csv
import io

from django.db import transaction
from django.db.models import Count
from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from ..eligibility import eligible_students
from ..models import Application, ApplicationEvent, DriveBranch, JobDrive, Policy
from ..permissions import IsApprovedCompany, IsCompany
from ..realtime import notify
from ..serializers import (CompanyOut, DriveOut, DriveSerializer, StatusUpdateSerializer,
                           StudentOut, application_out)
from .auth import Conflict

# The application pipeline as a state machine.
TRANSITIONS = {
    "applied": {"shortlisted", "rejected"},
    "shortlisted": {"interview_scheduled", "rejected"},
    "interview_scheduled": {"interview_scheduled", "selected", "rejected"},  # itself = reschedule
    "selected": set(),
    "rejected": set(),
}


def own_drive(request, drive_id):
    drive = JobDrive.objects.filter(id=drive_id, company=request.user.company).first()
    if drive is None:  # also hides other companies' drives
        raise NotFound("Drive not found")
    return drive


@api_view(["GET"])
@permission_classes([IsCompany])
def company(request):
    return Response(CompanyOut(request.user.company).data)


@api_view(["GET", "POST"])
@permission_classes([IsApprovedCompany])
def drives(request):
    if request.method == "POST":
        form = DriveSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = dict(form.validated_data)
        branches = dict.fromkeys(data.pop("branches"))
        with transaction.atomic():
            drive = JobDrive.objects.create(company=request.user.company, **data)
            DriveBranch.objects.bulk_create([DriveBranch(drive=drive, branch=b) for b in branches])
        return Response(DriveOut(drive).data, status=201)
    queryset = (request.user.company.drives.select_related("company")
                .prefetch_related("branch_rows")
                .annotate(applicants=Count("applications")).order_by("-id"))
    return Response([{**DriveOut(d).data, "applicants": d.applicants} for d in queryset])


@api_view(["GET", "PATCH"])
@permission_classes([IsApprovedCompany])
def drive_detail(request, drive_id):
    drive = own_drive(request, drive_id)
    if request.method == "PATCH":
        status = request.data.get("status")
        if status not in ("open", "closed"):
            raise ValidationError({"status": "Must be open or closed"})
        drive.status = status
        drive.save(update_fields=["status"])
        return Response(DriveOut(drive).data)
    applications = (drive.applications.select_related("student__user")
                    .prefetch_related("events", "student__applications")
                    .order_by("-student__cgpa", "id"))
    applied = {a.student_id for a in applications}
    return Response({
        "drive": DriveOut(drive).data,
        "applications": [{**application_out(a), "student": StudentOut(a.student).data}
                         for a in applications],
        # Contact details are shared only once a student applies.
        "eligible": [{"id": s.id, "name": s.name, "branch": s.branch, "cgpa": s.cgpa,
                      "backlogs": s.backlogs, "applied": s.id in applied}
                     for s in eligible_students(drive, Policy.current())],
    })


@api_view(["POST"])
@permission_classes([IsApprovedCompany])
def update_status(request, drive_id):
    """Bulk update inside one transaction: all rows move, or none do."""
    drive = own_drive(request, drive_id)
    form = StatusUpdateSerializer(data=request.data)
    form.is_valid(raise_exception=True)
    data = form.validated_data
    new, when = data["status"], data["interview_at"]
    if new == "interview_scheduled" and (when is None or when < timezone.now()):
        raise ValidationError({"detail": "Choose a future interview date and time"})

    ids = set(data["application_ids"])
    with transaction.atomic():
        rows = list(Application.objects.select_for_update(of=("self",))
                    .select_related("student").filter(id__in=ids, drive=drive))
        if len(rows) != len(ids):
            raise NotFound("Some applications were not found in this drive")
        for a in rows:
            if new not in TRANSITIONS[a.status]:
                raise Conflict(f"{a.student.name}: cannot move from "
                               f"'{a.get_status_display()}' to '{Application.Status(new).label}'")
        for a in rows:
            a.status = new
            if new == "interview_scheduled":
                a.interview_at, a.interview_venue = when, data["interview_venue"]
            a.save(update_fields=["status", "interview_at", "interview_venue"])
            ApplicationEvent.objects.create(application=a, status=new)
        label = Application.Status(new).label
        notify([{"user_id": a.student.user_id,
                 "message": f"{drive.company.name}, {drive.title}: {label}"} for a in rows])
    return Response({"updated": len(rows)})


def _safe_cell(value):
    """Stop spreadsheet formula injection from user-entered text."""
    if isinstance(value, str) and value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


@api_view(["GET"])
@permission_classes([IsApprovedCompany])
def export(request, drive_id):
    drive = own_drive(request, drive_id)
    kind = request.GET.get("type", "xlsx")
    status = request.GET.get("status", "shortlisted")
    if kind not in ("xlsx", "csv") or status not in ("all", *Application.Status.values):
        raise ValidationError({"detail": "Unknown export option"})
    header = ["Name", "Roll No", "Email", "Phone", "Branch", "CGPA", "Backlogs",
              "Passing Year", "Skills", "Status", "Interview"]
    queryset = drive.applications.select_related("student__user").order_by("-student__cgpa", "id")
    if status != "all":
        queryset = queryset.filter(status=status)
    rows = []
    for a in queryset:
        s = a.student
        interview = timezone.localtime(a.interview_at).strftime("%d-%m-%Y %H:%M") if a.interview_at else ""
        rows.append([_safe_cell(v) for v in [
            s.name, s.roll_no, s.user.email, s.phone, s.branch, s.cgpa, s.backlogs,
            s.passing_year, s.skills, a.get_status_display(), interview]])

    if kind == "csv":
        buffer = io.StringIO()
        csv.writer(buffer).writerows([header, *rows])
        content, mime = buffer.getvalue().encode("utf-8-sig"), "text/csv"
    else:
        book = Workbook()
        sheet = book.active
        sheet.title = "Students"
        for row in [header, *rows]:
            sheet.append(row)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for column, width in zip("ABCDEFGHIJK", [22, 16, 28, 16, 14, 8, 10, 13, 32, 20, 18]):
            sheet.column_dimensions[column].width = width
        sheet.freeze_panes = "A2"
        buffer = io.BytesIO()
        book.save(buffer)
        content = buffer.getvalue()
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response = HttpResponse(content, content_type=mime)
    response["Content-Disposition"] = f'attachment; filename="drive-{drive.id}-{status}.{kind}"'
    return response
