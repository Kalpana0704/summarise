from firebase_admin.auth import InvalidIdTokenError
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import APIException, AuthenticationFailed

from core.firebase import FirebaseConfigError, verify_id_token


class FirebaseUser:
    is_authenticated = True

    def __init__(self, uid, email):
        self.uid = uid
        self.pk = uid
        self.email = email


class FirebaseAuthentication(BaseAuthentication):
    def authenticate_header(self, request):
        return 'Bearer'

    def authenticate(self, request):
        header = request.headers.get('Authorization', '')
        scheme, _, token = header.partition(' ')
        if scheme != 'Bearer' or not token.strip():
            raise AuthenticationFailed('Missing or invalid authorization header')
        try:
            decoded = verify_id_token(token.strip())
        except FirebaseConfigError as exc:
            raise APIException('Server Firebase config missing. Check the backend environment.') from exc
        except (ValueError, InvalidIdTokenError) as exc:
            raise AuthenticationFailed('Invalid or expired token') from exc
        return FirebaseUser(decoded['uid'], decoded.get('email')), token.strip()


def verify_token_errors():
    from firebase_admin.auth import InvalidIdTokenError
    return InvalidIdTokenError
