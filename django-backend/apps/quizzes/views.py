from datetime import datetime, timezone

from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.quizzes import repository
from apps.quizzes.serializers import GenerateSerializer, ScoreSerializer
from apps.quizzes.services.ai import generate_quiz
from core.rate_limit import GenerationThrottle


class GenerateView(APIView):
    throttle_classes = [GenerationThrottle]

    def post(self, request):
        serializer = GenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        text, difficulty = values['text'], values['difficulty']
        generated = generate_quiz(text, difficulty)
        quiz = repository.create_quiz(request.user.uid, text, difficulty, values.get('title'), generated)
        return Response({'quiz': quiz}, status=201)


class QuizListView(APIView):
    def get(self, request):
        return Response({'quizzes': repository.list_quizzes(request.user.uid)})


class QuizDetailView(APIView):
    def get(self, request, id):
        return Response({'quiz': repository.get_quiz(request.user.uid, id)})


class SharedQuizView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, share_id):
        return Response({'quiz': repository.shared_quiz(share_id)})


class QuizShareView(APIView):
    def post(self, request, id):
        return Response(repository.update_quiz(request.user.uid, id, {'isShared': True}, enable_sharing=True))

    def delete(self, request, id):
        return Response(repository.update_quiz(request.user.uid, id, {'isShared': False}))


class QuizScoreView(APIView):
    def patch(self, request, id):
        serializer = ScoreSerializer(data=request.data)
        if not serializer.is_valid():
            raise ValidationError('Invalid score')
        score = serializer.validated_data['score']
        repository.update_quiz(request.user.uid, id, {'score': score, 'completedAt': datetime.now(timezone.utc)})
        return Response({'success': True, 'score': score})
