from django.db import transaction
from django.db.models import Avg, Count, Max
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from ..models import Application, Company, JobDrive, Policy, Student
from ..permissions import IsAdmin
from ..realtime import notify
from ..serializers import CompanyOut, DriveOut, PolicySerializer, StudentOut
from .auth import Conflict


@api_view(["GET"])
@permission_classes([IsAdmin])
def analytics(request):
    selected = Application.objects.filter(status="selected")
    # One entry per placed student: their best package.
    best = dict(selected.values("student_id").annotate(package=Max("drive__package_lpa"))
                .values_list("student_id", "package"))
    total = Student.objects.count()
    branches = []
    for row in (Student.objects.exclude(branch=None).values("branch")
                .annotate(total=Count("id")).order_by("branch")):
        placed = Student.objects.filter(branch=row["branch"], id__in=best).count()
        branches.append({**row, "placed": placed})
    return Response({
        "total_students": total,
        "verified_students": Student.objects.filter(verified=True).count(),
        "placed": len(best),
        "placement_rate": round(len(best) * 100 / total, 1) if total else 0,
        "highest_package": max(best.values(), default=0),
        "average_package": round(sum(best.values()) / len(best), 2) if best else 0,
        "pending_companies": Company.objects.filter(status="pending").count(),
        "branches": branches,
        "companies": [{"company": r["drive__company__name"], "selected": r["n"]} for r in
                      selected.values("drive__company_id", "drive__company__name")
                      .annotate(n=Count("id")).order_by("-n")],
        "statuses": dict(Application.objects.values("status").annotate(n=Count("id"))
                         .values_list("status", "n")),
    })


@api_view(["GET"])
@permission_classes([IsAdmin])
def companies(request):
    queryset = Company.objects.select_related("user").order_by("-id")
    return Response(CompanyOut(queryset, many=True).data)


@api_view(["PATCH"])
@permission_classes([IsAdmin])
def decide_company(request, company_id):
    company = Company.objects.filter(id=company_id).first()
    if company is None:
        raise NotFound("Company not found")
    status = request.data.get("status")
    if status not in ("approved", "rejected"):
        raise ValidationError({"status": "Must be approved or rejected"})
    company.status = status
    company.save(update_fields=["status"])
    notify([{"user_id": company.user_id, "message": f"Your company registration was {status}"}])
    return Response(CompanyOut(company).data)


@api_view(["GET"])
@permission_classes([IsAdmin])
def students(request):
    queryset = Student.objects.select_related("user").prefetch_related("applications").order_by("name")
    return Response(StudentOut(queryset, many=True).data)


@api_view(["PATCH"])
@permission_classes([IsAdmin])
def verify_student(request, student_id):
    verified = request.data.get("verified")
    if not isinstance(verified, bool):
        raise ValidationError({"verified": "Must be true or false"})
    with transaction.atomic():
        student = Student.objects.select_for_update().filter(id=student_id).first()
        if student is None:
            raise NotFound("Student not found")
        if verified:
            if student.cgpa is None:
                raise ValidationError({"detail": "Student has not completed their profile"})
            # The TPO must have seen the current marks, not an older page.
            seen = (request.data.get("cgpa"), request.data.get("backlogs"))
            if seen != (student.cgpa, student.backlogs):
                raise Conflict("The student changed their details. Reload and check again.")
        student.verified = verified
        student.save(update_fields=["verified"])
        notify([{"user_id": student.user_id,
                 "message": "Your academic details were verified" if verified
                 else "Your verification was removed"}])
    return Response(StudentOut(student).data)


@api_view(["GET"])
@permission_classes([IsAdmin])
def drives(request):
    queryset = (JobDrive.objects.select_related("company").prefetch_related("branch_rows")
                .annotate(applicants=Count("applications")).order_by("-id"))
    return Response([{**DriveOut(d).data, "applicants": d.applicants} for d in queryset])


@api_view(["GET", "PUT"])
@permission_classes([IsAdmin])
def policy(request):
    current = Policy.current()
    if request.method == "PUT":
        form = PolicySerializer(data=request.data)
        form.is_valid(raise_exception=True)
        for field, value in form.validated_data.items():
            setattr(current, field, value)
        current.save()
    return Response(PolicySerializer(current).data)
