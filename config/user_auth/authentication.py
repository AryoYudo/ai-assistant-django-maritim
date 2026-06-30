from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.tokens import AccessToken

from .models import Auth


class CustomJWTAuthentication(BaseAuthentication):
    def authenticate(self, request):
        auth_header = request.headers.get('Authorization')

        if not auth_header:
            return None

        try:
            token = auth_header.split(" ")[1]
            decoded = AccessToken(token)

            user_id = decoded.get("user_id")

            if not user_id:
                raise AuthenticationFailed("Token tidak valid")

            user = Auth.objects.filter(user_id=user_id).first()

            if not user:
                raise AuthenticationFailed("User tidak ditemukan")

            return (user, None)

        except Exception as e:
            raise AuthenticationFailed(f"Token invalid: {str(e)}")