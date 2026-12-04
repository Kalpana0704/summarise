from django.urls import re_path

from .views import ProfileView

urlpatterns = [re_path(r'^me/?$', ProfileView.as_view())]
