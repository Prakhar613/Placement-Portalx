from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from ..eligibility import ineligibility_reasons
from ..models import Application, ApplicationEvent, JobDrive, Policy, Resume, Student
from ..permissions import IsStudent
from ..realtime import notify
from ..serializers import DriveOut, StudentOut, StudentProfileSerializer, application_out
from .auth import Conflict

MAX_RESUME_BYTES = 2 * 1024 * 1024
ACADEMIC_FIELDS = ("roll_no", "branch", "cgpa", "backlogs", "passing_year")


@api_view(["GET", "PUT"])
@permission_classes([IsStudent])
def profile(request):
    student = request.user.student
    if request.method == "PUT":
        form = StudentProfileSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if any(getattr(student, f) != data[f] for f in ACADEMIC_FIELDS):
            student.verified = False  # changed marks must be re-checked by the TPO
        for field, value in data.items():
            setattr(student, field, value)
        try:
            with transaction.atomic():
                student.save()
        except IntegrityError:
            raise Conflict("This roll number is already registered")
    return Response(StudentOut(student).data)


@api_view(["POST"])
@permission_classes([IsStudent])
def upload_resume(request):
    upload = request.FILES.get("file")
    if upload is None:
        raise ValidationError({"detail": "Choose a file"})
    if upload.size > MAX_RESUME_BYTES:
        return Response({"detail": "Resume must be 2 MB or smaller"}, status=413)
    if upload.read(5) != b"%PDF-":
        raise ValidationError({"detail": "Only PDF files are accepted"})
    upload.seek(0)
    student = request.user.student
    with transaction.atomic():
        Resume.objects.update_or_create(student=student, defaults={"data": upload.read()})
        student.has_resume = True
        student.save(update_fields=["has_resume"])
    return Response(StudentOut(student).data)


@api_view(["GET"])
def download_resume(request, student_id):
    user = request.user
    student = Student.objects.filter(id=student_id).first()
    allowed = student is not None and (
        user.role == "admin"
        or (user.role == "student" and student.user_id == user.id)
        or (user.role == "hr" and user.company.status == "approved"
            and student.applications.filter(drive__company=user.company).exists())
    )
    # Same answer for "missing" and "forbidden", so ids cannot be probed.
    if not allowed or not student.has_resume:
        raise NotFound("Resume not found")
    response = HttpResponse(bytes(student.resume.data), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="resume-{student.id}.pdf"'
    return response


def open_drives():
    return (JobDrive.objects.filter(status="open", deadline__gte=timezone.localdate(),
                                    company__status="approved")
            .select_related("company").prefetch_related("branch_rows").order_by("deadline", "id"))


@api_view(["GET"])
@permission_classes([IsStudent])
def drives(request):
    student = request.user.student
    policy = Policy.current()
    applied = set(student.applications.values_list("drive_id", flat=True))
    eligible, hidden = [], {}
    for drive in open_drives().exclude(id__in=applied):
        reasons = ineligibility_reasons(student, drive, policy)
        if not reasons:
            eligible.append(drive)
        for reason in reasons:
            hidden[reason] = hidden.get(reason, 0) + 1
    # Ineligible drives are never listed, only why some are hidden.
    return Response({"drives": DriveOut(eligible, many=True).data, "hidden_reasons": hidden})


@api_view(["POST"])
@permission_classes([IsStudent])
def apply(request, drive_id):
    student = request.user.student
    drive = open_drives().filter(id=drive_id).first()
    if drive is None:
        raise NotFound("This drive is not open")
    # Checked again on the server: hiding a button is not security.
    reasons = ineligibility_reasons(student, drive, Policy.current())
    if reasons:
        raise PermissionDenied(reasons[0])
    if not student.has_resume:
        raise ValidationError({"detail": "Upload your resume before applying"})
    try:
        with transaction.atomic():
            application = Application.objects.create(student=student, drive=drive)
            ApplicationEvent.objects.create(application=application, status="applied")
            notify([{"user_id": drive.company.user_id,
                     "message": f"{student.name} applied for {drive.title}"}])
    except IntegrityError:  # the database constraint also stops double clicks
        raise Conflict("You have already applied to this drive")
    return Response(application_out(application), status=201)


@api_view(["GET"])
@permission_classes([IsStudent])
def applications(request):
    queryset = (request.user.student.applications.select_related("drive__company")
                .prefetch_related("events", "drive__branch_rows").order_by("-applied_at", "-id"))
    return Response([{**application_out(a), "drive": DriveOut(a.drive).data} for a in queryset])
