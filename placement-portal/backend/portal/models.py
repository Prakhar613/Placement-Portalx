"""Database schema.

User 1-1 Student / Company
Company 1-N JobDrive N-M Branch (stored as DriveBranch rows)
Student N-M JobDrive through Application (status, interview, history)
"""
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

BRANCHES = ["BCA", "B.Tech CSE", "B.Tech IT", "B.Tech ECE", "B.Tech ME", "B.Tech CE", "MCA", "MBA"]
BRANCH_CHOICES = [(b, b) for b in BRANCHES]


class UserManager(BaseUserManager):
    def create_user(self, email, password, role):
        user = self.model(email=email.lower(), role=role)
        user.set_password(password)
        user.save(using=self._db)
        return user


class User(AbstractBaseUser):
    class Role(models.TextChoices):
        ADMIN = "admin"
        HR = "hr"
        STUDENT = "student"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = UserManager()
    USERNAME_FIELD = "email"


class Student(models.Model):
    user = models.OneToOneField(User, models.CASCADE, related_name="student")
    name = models.CharField(max_length=120)
    roll_no = models.CharField(max_length=40, unique=True, null=True)
    phone = models.CharField(max_length=20, blank=True)
    branch = models.CharField(max_length=30, choices=BRANCH_CHOICES, null=True, db_index=True)
    cgpa = models.FloatField(null=True, db_index=True,
                             validators=[MinValueValidator(0), MaxValueValidator(10)])
    backlogs = models.PositiveSmallIntegerField(null=True)
    passing_year = models.PositiveSmallIntegerField(null=True)
    skills = models.CharField(max_length=500, blank=True)
    has_resume = models.BooleanField(default=False)
    # Set by the TPO after checking marksheets; reset when academic data changes.
    verified = models.BooleanField(default=False)

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(cgpa__isnull=True) | Q(cgpa__gte=0, cgpa__lte=10), name="cgpa_range")]

    @property
    def placed(self):
        return any(a.status == "selected" for a in self.applications.all())


class Resume(models.Model):
    """The PDF lives in the database: free hosts wipe local files on every restart.
    A separate table keeps these large values out of ordinary student queries."""
    student = models.OneToOneField(Student, models.CASCADE, primary_key=True, related_name="resume")
    data = models.BinaryField()


class Company(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        APPROVED = "approved"
        REJECTED = "rejected"

    user = models.OneToOneField(User, models.CASCADE, related_name="company")
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120)
    website = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)


class JobDrive(models.Model):
    company = models.ForeignKey(Company, models.CASCADE, related_name="drives")
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=120, blank=True)
    package_lpa = models.FloatField()
    min_cgpa = models.FloatField(default=0)
    max_backlogs = models.PositiveSmallIntegerField(default=0)
    passing_year = models.PositiveSmallIntegerField(null=True, blank=True)  # empty = any batch
    deadline = models.DateField()
    status = models.CharField(max_length=10, choices=[("open", "open"), ("closed", "closed")],
                              default="open")

    @property
    def branches(self):
        return [row.branch for row in self.branch_rows.all()]


class DriveBranch(models.Model):
    drive = models.ForeignKey(JobDrive, models.CASCADE, related_name="branch_rows")
    branch = models.CharField(max_length=30, choices=BRANCH_CHOICES)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["drive", "branch"], name="uniq_drive_branch")]


class Application(models.Model):
    class Status(models.TextChoices):
        APPLIED = "applied"
        SHORTLISTED = "shortlisted"
        INTERVIEW = "interview_scheduled", "Interview Scheduled"
        SELECTED = "selected"
        REJECTED = "rejected"

    student = models.ForeignKey(Student, models.CASCADE, related_name="applications")
    drive = models.ForeignKey(JobDrive, models.CASCADE, related_name="applications")
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.APPLIED)
    interview_at = models.DateTimeField(null=True, blank=True)
    interview_venue = models.CharField(max_length=200, blank=True)
    applied_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "drive"], name="uniq_student_drive")]


class ApplicationEvent(models.Model):
    """Audit trail: one row per status change."""
    application = models.ForeignKey(Application, models.CASCADE, related_name="events")
    status = models.CharField(max_length=25)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Policy(models.Model):
    """College-wide placement rules set by the TPO (a single row, pk=1)."""
    min_cgpa = models.FloatField(default=0)
    max_backlogs = models.PositiveSmallIntegerField(default=10)
    allow_placed = models.BooleanField(default=False)

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]
