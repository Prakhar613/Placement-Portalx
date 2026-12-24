"""python manage.py seed_demo [--reset]"""
import os
from datetime import timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from portal.models import (Application, ApplicationEvent, Company, DriveBranch, JobDrive, Policy,
                           Resume, Student, User)

PASSWORD = os.getenv("DEMO_PASSWORD") or "Demo@1234"


def sample_pdf(name: str) -> bytes:
    """A tiny valid one-page PDF used as a placeholder resume."""
    stream = f"BT /F1 20 Tf 72 720 Td (Sample resume: {name}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    return out + b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objects) + 1, xref)


class Command(BaseCommand):
    help = "Create demo accounts, drives and applications"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="delete ALL data first")

    def handle(self, *args, reset=False, **options):
        if reset:
            call_command("flush", interactive=False, verbosity=0)
        if os.getenv("RENDER") and len(os.getenv("DEMO_PASSWORD", "")) < 10:
            raise CommandError("On a public server set DEMO_PASSWORD (10+ characters).")
        if User.objects.exists():
            self.stdout.write("Data already exists. Use --reset to start again.")
            return
        with transaction.atomic():
            seed()
        self.stdout.write("Demo data created. Password: DEMO_PASSWORD, or Demo@1234 if not set.\n"
                          "  TPO    : tpo@college.example\n"
                          "  HR     : hr@technova.example | hr@cloudpeak.example | hr@datasprint.example\n"
                          "  Student: aarav@student.example (also priya, rohan, isha, kabir, meera, vivek)")


def seed():
    User.objects.create_user("tpo@college.example", PASSWORD, "admin")
    Policy.objects.create(pk=1, min_cgpa=6.0, max_backlogs=2, allow_placed=False)

    companies = {}
    for key, name, person, status in [
        ("technova", "TechNova Labs", "Neha Verma", "approved"),
        ("cloudpeak", "CloudPeak Systems", "Arjun Mehta", "approved"),
        ("datasprint", "DataSprint Analytics", "Sana Khan", "pending"),
    ]:
        user = User.objects.create_user(f"hr@{key}.example", PASSWORD, "hr")
        companies[key] = Company.objects.create(
            user=user, name=name, contact_person=person, status=status,
            description=f"{name} is a demo company.")

    students = {}
    for number, (key, name, branch, cgpa, backlogs, verified) in enumerate([
        ("aarav", "Aarav Sharma", "BCA", 8.4, 0, True),
        ("priya", "Priya Singh", "B.Tech CSE", 9.1, 0, True),
        ("rohan", "Rohan Gupta", "BCA", 7.3, 0, True),
        ("isha", "Isha Yadav", "B.Tech IT", 8.0, 0, True),
        ("kabir", "Kabir Ali", "B.Tech CSE", 6.4, 1, True),
        ("meera", "Meera Tripathi", "MCA", 7.8, 0, True),
        ("vivek", "Vivek Mishra", "BCA", 7.9, 0, False),
    ], 1):
        user = User.objects.create_user(f"{key}@student.example", PASSWORD, "student")
        student = Student(user=user, name=name, roll_no=f"UU24{number:03d}", branch=branch,
                          cgpa=cgpa, backlogs=backlogs, passing_year=2027,
                          skills="Python, SQL, JavaScript", verified=verified, has_resume=True)
        student.save()
        Resume.objects.create(student=student, data=sample_pdf(name))
        students[key] = student

    def drive(company, title, package, cgpa, branches, days, location):
        d = JobDrive.objects.create(
            company=companies[company], title=title, package_lpa=package, min_cgpa=cgpa,
            passing_year=2027, location=location,
            description=f"Hiring {title}s from the 2027 batch.",
            deadline=timezone.localdate() + timedelta(days=days))
        for branch in branches:
            DriveBranch.objects.create(drive=d, branch=branch)
        return d

    python_dev = drive("technova", "Python Developer", 7.5, 7.0, ["BCA", "B.Tech CSE", "B.Tech IT"], 30, "Noida")
    drive("technova", "Support Engineer", 4.2, 6.0, ["BCA", "MCA"], 20, "Lucknow")
    cloud = drive("cloudpeak", "Cloud Associate", 12.0, 8.0, ["B.Tech CSE", "B.Tech IT", "BCA"], 45, "Bengaluru")

    interview = timezone.localtime() + timedelta(days=7)
    interview = interview.replace(hour=11, minute=0, second=0, microsecond=0)
    path = ["applied", "shortlisted", "interview_scheduled", "selected"]
    for who, d, status in [
        ("priya", cloud, "selected"), ("aarav", python_dev, "interview_scheduled"),
        ("rohan", python_dev, "shortlisted"), ("isha", python_dev, "applied"),
    ]:
        scheduled = status == "interview_scheduled"
        application = Application.objects.create(
            student=students[who], drive=d, status=status,
            interview_at=interview if scheduled else None,
            interview_venue="Seminar Hall, Block A" if scheduled else "")
        for step in path[:path.index(status) + 1]:
            ApplicationEvent.objects.create(application=application, status=step)
