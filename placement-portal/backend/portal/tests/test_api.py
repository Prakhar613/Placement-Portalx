import io
from datetime import timedelta

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from portal import realtime
from portal.management.commands.seed_demo import PASSWORD, sample_pdf

pytestmark = pytest.mark.django_db
NAMES = ["aarav", "priya", "rohan", "isha", "kabir", "meera", "vivek"]


@pytest.fixture(autouse=True)
def demo(settings, monkeypatch):
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast tests only
    sent = []
    monkeypatch.setattr(realtime, "_send", sent.extend)
    cache.clear()
    call_command("seed_demo", verbosity=0, stdout=io.StringIO())
    return sent


def login(email):
    client = APIClient()
    r = client.post("/api/login", {"email": email, "password": PASSWORD}, format="json")
    assert r.status_code == 200, r.content
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['token']}")
    return client


def student(name):
    return login(f"{name}@student.example")


def hr(name="technova"):
    return login(f"hr@{name}.example")


def admin():
    return login("tpo@college.example")


def drive_id(client, title):
    return next(d["id"] for d in client.get("/api/hr/drives").data if d["title"] == title)


def titles(client):
    return {d["title"] for d in client.get("/api/student/drives").data["drives"]}


def profile_body(client, **changes):
    p = client.get("/api/student/profile").data
    keys = ["name", "roll_no", "phone", "branch", "cgpa", "backlogs", "passing_year", "skills"]
    return {**{k: p[k] for k in keys}, **changes}


def test_role_based_access():
    s = student("aarav")
    assert APIClient().get("/api/admin/analytics").status_code == 401
    assert s.get("/api/admin/analytics").status_code == 403
    assert s.get("/api/hr/drives").status_code == 403
    bad = APIClient()
    bad.credentials(HTTP_AUTHORIZATION="Bearer nonsense")
    assert bad.get("/api/me").status_code == 401
    wrong = APIClient().post("/api/login", {"email": "tpo@college.example", "password": "x"})
    assert wrong.status_code == 401


def test_cannot_register_as_admin_or_reuse_email():
    body = {"email": "New@student.example", "password": "Tr1cky-pass!", "name": "New", "role": "admin"}
    client = APIClient()
    r = client.post("/api/register/student", body, format="json")
    assert r.status_code == 201 and r.data["user"]["role"] == "student"
    body["email"] = "new@student.example"
    assert client.post("/api/register/student", body, format="json").status_code == 409
    body.update(email="weak@student.example", password="password")
    assert client.post("/api/register/student", body, format="json").status_code == 400


def test_pending_company_is_blocked_until_approved():
    pending, tpo = hr("datasprint"), admin()
    assert pending.get("/api/hr/drives").status_code == 403
    company = next(c for c in tpo.get("/api/admin/companies").data if c["status"] == "pending")
    tpo.patch(f"/api/admin/companies/{company['id']}", {"status": "approved"}, format="json")
    assert pending.get("/api/hr/drives").status_code == 200


def test_eligibility_rules():
    assert titles(student("kabir")) == set()      # has a backlog
    assert titles(student("vivek")) == set()      # not verified
    assert titles(student("meera")) == {"Support Engineer"}
    assert titles(student("priya")) == set()      # already placed


@pytest.mark.parametrize("allow_placed", [False, True])
def test_database_filter_matches_python_rules(allow_placed):
    admin().put("/api/admin/policy", {"min_cgpa": 7.5, "max_backlogs": 0,
                                      "allow_placed": allow_placed}, format="json")
    company = hr()
    seen = {name: titles(student(name)) for name in NAMES}
    for d in company.get("/api/hr/drives").data:
        eligible = company.get(f"/api/hr/drives/{d['id']}").data["eligible"]
        from_db = {s["name"].split()[0].lower() for s in eligible if not s["applied"]}
        assert from_db == {n for n in NAMES if d["title"] in seen[n]}


def test_apply_is_checked_on_server(demo, django_capture_on_commit_callbacks):
    company = hr()
    support = drive_id(company, "Support Engineer")
    python_dev = drive_id(company, "Python Developer")
    assert student("kabir").post(f"/api/student/drives/{python_dev}/apply").status_code == 403
    meera = student("meera")
    with django_capture_on_commit_callbacks(execute=True):
        assert meera.post(f"/api/student/drives/{support}/apply").status_code == 201
    assert "Meera" in demo[-1]["message"]
    assert meera.post(f"/api/student/drives/{support}/apply").status_code == 409


def test_editing_marks_removes_verification():
    s = student("aarav")
    body = profile_body(s)
    assert s.put("/api/student/profile", body, format="json").data["verified"] is True
    body["cgpa"] = 9.9
    updated = s.put("/api/student/profile", body, format="json").data
    assert updated["verified"] is False
    stale = {"verified": True, "cgpa": 8.4, "backlogs": 0}
    r = admin().patch(f"/api/admin/students/{updated['id']}", stale, format="json")
    assert r.status_code == 409


def test_status_pipeline_and_privacy(demo, django_capture_on_commit_callbacks):
    company, other = hr(), hr("cloudpeak")
    url = f"/api/hr/drives/{drive_id(company, 'Python Developer')}"
    apps = {a["student"]["name"].split()[0]: a for a in company.get(url).data["applications"]}
    assert other.get(url).status_code == 404

    def move(who, status, **extra):
        body = {"application_ids": [apps[w]["id"] for w in who], "status": status, **extra}
        with django_capture_on_commit_callbacks(execute=True):
            return company.post(f"{url}/status", body, format="json")

    assert move(["Isha"], "selected").status_code == 409               # cannot skip stages
    assert move(["Isha", "Rohan"], "shortlisted").status_code == 409   # all or nothing
    assert demo == []                                                  # nothing was announced
    assert move(["Isha"], "shortlisted").status_code == 200
    assert move(["Isha"], "interview_scheduled").status_code == 400    # date required
    when = (timezone.now() + timedelta(days=3)).isoformat()
    assert move(["Isha"], "interview_scheduled", interview_at=when).status_code == 200
    mine = student("isha").get("/api/student/applications").data
    assert mine[0]["status"] == "interview_scheduled" and len(mine[0]["history"]) == 3
    assert len(demo) == 2

    isha = apps["Isha"]["student"]["id"]
    assert company.get(f"/api/resumes/{isha}").status_code == 200
    assert other.get(f"/api/resumes/{isha}").status_code == 404


def test_export_and_formula_injection():
    s = student("rohan")
    s.put("/api/student/profile", profile_body(s, skills="=1+1"), format="json")
    company = hr()
    url = f"/api/hr/drives/{drive_id(company, 'Python Developer')}/export"
    rows = list(load_workbook(io.BytesIO(company.get(url).content)).active.values)
    assert len(rows) == 2 and rows[1][0] == "Rohan Gupta" and rows[1][8] == "'=1+1"
    text = company.get(url + "?type=csv&status=all").content.decode("utf-8-sig")
    assert len(text.strip().splitlines()) == 4


def test_resume_must_be_small_pdf():
    s = student("aarav")

    def send(data):
        file = SimpleUploadedFile("cv.pdf", data, "application/pdf")
        return s.post("/api/student/resume", {"file": file}, format="multipart").status_code

    assert send(b"MZ not a pdf") == 400
    assert send(b"%PDF-" + b"0" * (2 * 1024 * 1024)) == 413
    assert send(sample_pdf("Aarav")) == 200
    pid = s.get("/api/student/profile").data["id"]
    assert s.get(f"/api/resumes/{pid}").content == sample_pdf("Aarav")


def test_analytics():
    a = admin().get("/api/admin/analytics").data
    assert (a["total_students"], a["placed"], a["highest_package"]) == (7, 1, 12.0)


def test_past_deadline_rejected():
    body = {"title": "Old", "package_lpa": 3, "branches": ["BCA"],
            "deadline": str(timezone.localdate() - timedelta(days=1))}
    assert hr().post("/api/hr/drives", body, format="json").status_code == 400
