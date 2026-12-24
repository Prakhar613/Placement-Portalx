from django.urls import path

from .views import auth, company, student, tpo

urlpatterns = [
    path("register/student", auth.RegisterStudent.as_view()),
    path("register/company", auth.RegisterCompany.as_view()),
    path("login", auth.Login.as_view()),
    path("me", auth.me),
    path("branches", auth.branches),

    path("student/profile", student.profile),
    path("student/resume", student.upload_resume),
    path("student/drives", student.drives),
    path("student/drives/<int:drive_id>/apply", student.apply),
    path("student/applications", student.applications),
    path("resumes/<int:student_id>", student.download_resume),

    path("hr/company", company.company),
    path("hr/drives", company.drives),
    path("hr/drives/<int:drive_id>", company.drive_detail),
    path("hr/drives/<int:drive_id>/status", company.update_status),
    path("hr/drives/<int:drive_id>/export", company.export),

    path("admin/analytics", tpo.analytics),
    path("admin/companies", tpo.companies),
    path("admin/companies/<int:company_id>", tpo.decide_company),
    path("admin/students", tpo.students),
    path("admin/students/<int:student_id>", tpo.verify_student),
    path("admin/drives", tpo.drives),
    path("admin/policy", tpo.policy),
]
