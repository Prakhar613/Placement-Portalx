from django.contrib.auth.password_validation import validate_password
from django.utils import timezone
from rest_framework import serializers

from .models import BRANCHES, Company, JobDrive, Student


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(max_length=128, validators=[validate_password])
    name = serializers.CharField(min_length=2, max_length=120)


class CompanyRegisterSerializer(RegisterSerializer):
    contact_person = serializers.CharField(min_length=2, max_length=120)
    website = serializers.CharField(max_length=200, allow_blank=True, default="")
    description = serializers.CharField(max_length=2000, allow_blank=True, default="")


class StudentProfileSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=2, max_length=120)
    roll_no = serializers.CharField(max_length=40)
    phone = serializers.CharField(max_length=20, allow_blank=True, default="")
    branch = serializers.ChoiceField(BRANCHES)
    cgpa = serializers.FloatField(min_value=0, max_value=10)
    backlogs = serializers.IntegerField(min_value=0, max_value=50)
    passing_year = serializers.IntegerField(min_value=2000, max_value=2100)
    skills = serializers.CharField(max_length=500, allow_blank=True, default="")


class DriveSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=2, max_length=150)
    description = serializers.CharField(max_length=4000, allow_blank=True, default="")
    location = serializers.CharField(max_length=120, allow_blank=True, default="")
    package_lpa = serializers.FloatField(min_value=0.1, max_value=1000)
    min_cgpa = serializers.FloatField(min_value=0, max_value=10, default=0)
    max_backlogs = serializers.IntegerField(min_value=0, max_value=50, default=0)
    passing_year = serializers.IntegerField(min_value=2000, max_value=2100, allow_null=True, default=None)
    branches = serializers.ListField(child=serializers.ChoiceField(BRANCHES), allow_empty=False)
    deadline = serializers.DateField()

    def validate_deadline(self, value):
        if value < timezone.localdate():
            raise serializers.ValidationError("Deadline cannot be in the past")
        return value


class StatusUpdateSerializer(serializers.Serializer):
    application_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False,
                                            max_length=500)
    status = serializers.ChoiceField(["shortlisted", "interview_scheduled", "selected", "rejected"])
    interview_at = serializers.DateTimeField(required=False, allow_null=True, default=None)
    interview_venue = serializers.CharField(max_length=200, allow_blank=True, default="")


class PolicySerializer(serializers.Serializer):
    min_cgpa = serializers.FloatField(min_value=0, max_value=10)
    max_backlogs = serializers.IntegerField(min_value=0, max_value=50)
    allow_placed = serializers.BooleanField()


# ---- output ----

class StudentOut(serializers.ModelSerializer):
    email = serializers.CharField(source="user.email")
    placed = serializers.BooleanField()

    class Meta:
        model = Student
        fields = ["id", "name", "email", "roll_no", "phone", "branch", "cgpa", "backlogs",
                  "passing_year", "skills", "has_resume", "verified", "placed"]


class CompanyOut(serializers.ModelSerializer):
    email = serializers.CharField(source="user.email")

    class Meta:
        model = Company
        fields = ["id", "name", "email", "contact_person", "website", "description", "status"]


class DriveOut(serializers.ModelSerializer):
    company = serializers.CharField(source="company.name")
    branches = serializers.ListField()

    class Meta:
        model = JobDrive
        fields = ["id", "company", "title", "description", "location", "package_lpa", "min_cgpa",
                  "max_backlogs", "passing_year", "branches", "deadline", "status"]


def application_out(a):
    date_field = serializers.DateTimeField()
    return {
        "id": a.id, "status": a.status, "interview_venue": a.interview_venue,
        "interview_at": date_field.to_representation(a.interview_at) if a.interview_at else None,
        "applied_at": date_field.to_representation(a.applied_at),
        "history": [{"status": e.status, "at": date_field.to_representation(e.at)}
                    for e in a.events.all()],
    }
