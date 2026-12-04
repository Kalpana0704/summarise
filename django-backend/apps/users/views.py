from datetime import datetime, timezone
from math import floor

from google.api_core.exceptions import AlreadyExists
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.quizzes.repository import user_quizzes
from core.firebase import get_firestore


class ProfileView(APIView):
    def get(self, request):
        uid, email = request.user.uid, request.user.email
        ref = get_firestore().collection('users').document(uid)
        profile = ref.get().to_dict()
        if profile is None:
            profile = {
                'email': email,
                'displayName': email.split('@')[0] if email else 'User',
                'createdAt': datetime.now(timezone.utc),
                'quizzesTaken': 0,
            }
            try:
                ref.create(profile)
            except AlreadyExists:
                profile = ref.get().to_dict() or profile
        quizzes = [doc.to_dict() for doc in user_quizzes(uid).stream()]
        scores = [quiz['score'] for quiz in quizzes if quiz.get('score') is not None]
        average = floor(10 * sum(scores) / len(scores) + 0.5) / 10 if scores else 0
        return Response({'user': {
            'uid': uid, 'email': email, 'displayName': profile.get('displayName'),
            'quizzesTaken': len(quizzes), 'quizzesCompleted': len(scores), 'averageScore': average,
        }})
