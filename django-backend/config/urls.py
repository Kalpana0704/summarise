from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import include, path, re_path
from django.views.decorators.http import require_safe


@require_safe
def health(_request):
    return JsonResponse({'status': 'ok', 'service': 'story-quiz-api'})


@require_safe
def home(_request):
    return redirect(settings.CLIENT_URL)


def bad_request(_request, _exception):
    return JsonResponse({'error': 'Invalid request'}, status=400)


def not_found(_request, _exception):
    return JsonResponse({'error': 'Not found'}, status=404)


handler400 = bad_request
handler404 = not_found
urlpatterns = [
    re_path(r'^health/?$', health),
    path('', home),
    re_path(r'^api/users/', include('apps.users.urls')),
    re_path(r'^api/quizzes(?:/|$)', include('apps.quizzes.urls')),
]
