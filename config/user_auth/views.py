from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from .models import Auth

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError

from rest_framework_simplejwt.tokens import RefreshToken

@api_view(['POST'])
def login(request):
    badge_no = request.data.get("badge_no")
    password = request.data.get("password")

    try:
        user = Auth.objects.get(badge_no=badge_no)
    except Auth.DoesNotExist:
        return Response({
            "message": "User tidak ditemukan"
        }, status=status.HTTP_404_NOT_FOUND)

    # cek password hash
    if not check_password(password, user.password):
        return Response({
            "message": "Password salah"
        }, status=status.HTTP_401_UNAUTHORIZED)

    # generate JWT
    refresh = RefreshToken()
    refresh['user_id'] = user.user_id
    refresh['badge_no'] = user.badge_no
    
    return Response({
        "message": "Login berhasil",
        "access_token": str(refresh.access_token),
        "refresh_token": str(refresh),
        "user": {
            "user_id": user.user_id,
            "badge_no": user.badge_no,
            "name": user.employee_name,
            "position": user.employee_position
        }
    })
    
@api_view(['POST'])
def register(request):
    badge_no = request.data.get("badge_no")
    password = request.data.get("password")
    employee_name = request.data.get("employee_name")
    employee_position = request.data.get("employee_position")
    employee_departement = request.data.get("employee_departement")

    # validasi basic
    if not badge_no or not password:
        return Response({
            "message": "badge_no dan password wajib diisi"
        }, status=status.HTTP_400_BAD_REQUEST)

    # cek user sudah ada
    if Auth.objects.filter(badge_no=badge_no).exists():
        return Response({
            "message": "User sudah terdaftar"
        }, status=status.HTTP_400_BAD_REQUEST)

    try:
        user = Auth.objects.create(
            badge_no=badge_no,
            password=make_password(password),  # 🔐 hash password
            employee_name=employee_name,
            employee_position=employee_position,
            employee_departement=employee_departement
        )
    except IntegrityError:
        return Response({
            "message": "Gagal membuat user"
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({
        "message": "Register berhasil",
        "user": {
            "user_id": user.user_id,
            "badge_no": user.badge_no,
            "name": user.employee_name,
            "position": user.employee_position
        }
    }, status=status.HTTP_201_CREATED)