from django.db import IntegrityError, transaction
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.exceptions import APIException, AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import AccessToken

from ..models import BRANCHES, Company, Student, User
from ..serializers import CompanyRegisterSerializer, RegisterSerializer


class Conflict(APIException):
    status_code = 409
    default_detail = "Conflict"


def user_out(user):
    name = {"student": lambda: user.student.name, "hr": lambda: user.company.name,
            "admin": lambda: "Placement Cell"}[user.role]()
    return {"email": user.email, "role": user.role, "name": name}


def session(user):
    return {"token": str(AccessToken.for_user(user)), "user": user_out(user)}


class PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"  # slows down password guessing


def create_account(data, role, make_profile):
    try:
        with transaction.atomic():
            user = User.objects.create_user(data["email"], data["password"], role)
            make_profile(user)
    except IntegrityError:
        raise Conflict("An account with this email already exists")
    return Response(session(user), status=201)


class RegisterStudent(PublicView):
    def post(self, request):
        form = RegisterSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        return create_account(data, "student",
                              lambda u: Student.objects.create(user=u, name=data["name"]))


class RegisterCompany(PublicView):
    def post(self, request):
        form = CompanyRegisterSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        fields = {k: data[k] for k in ("name", "contact_person", "website", "description")}
        return create_account(data, "hr", lambda u: Company.objects.create(user=u, **fields))


class Login(PublicView):
    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        password = str(request.data.get("password", ""))
        user = User.objects.filter(email=email).first()
        if user is None or not user.is_active or not user.check_password(password):
            raise AuthenticationFailed("Incorrect email or password")
        return Response(session(user))

    def get_authenticate_header(self, request):
        return "Bearer"  # keeps the status 401 instead of 403


@api_view(["GET"])
def me(request):
    return Response(user_out(request.user))


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def branches(request):
    return Response(BRANCHES)
