from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r'^$', views.QuizListView.as_view()),
    re_path(r'^generate/?$', views.GenerateView.as_view()),
    re_path(r'^share/(?P<share_id>[^/]+)/?$', views.SharedQuizView.as_view()),
    re_path(r'^(?P<id>[^/]+)/score/?$', views.QuizScoreView.as_view()),
    re_path(r'^(?P<id>[^/]+)/share/?$', views.QuizShareView.as_view()),
    re_path(r'^(?P<id>[^/]+)/?$', views.QuizDetailView.as_view()),
]
