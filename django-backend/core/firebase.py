import os
from threading import Lock

from firebase_admin import auth, credentials, firestore, get_app, initialize_app

_init_lock = Lock()


class FirebaseConfigError(RuntimeError):
    pass


def init_firebase():
    with _init_lock:
        try:
            return get_app()
        except ValueError:
            pass
        project_id = os.getenv('FIREBASE_PROJECT_ID')
        client_email = os.getenv('FIREBASE_CLIENT_EMAIL')
        private_key = os.getenv('FIREBASE_PRIVATE_KEY', '').replace('\\n', '\n')
        if not all((project_id, client_email, private_key)):
            raise FirebaseConfigError('Missing Firebase Admin credentials')
        try:
            certificate = credentials.Certificate({
                'type': 'service_account', 'project_id': project_id,
                'client_email': client_email, 'private_key': private_key,
                'token_uri': 'https://oauth2.googleapis.com/token',
            })
        except ValueError as exc:
            raise FirebaseConfigError('Invalid Firebase Admin credentials') from exc
        return initialize_app(certificate)


def get_firestore():
    return firestore.client(app=init_firebase())


def verify_id_token(token):
    return auth.verify_id_token(token, app=init_firebase())
