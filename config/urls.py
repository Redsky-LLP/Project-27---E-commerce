from django.urls import path

from preview import views

urlpatterns = [
    path("", views.catalogue, name="catalogue"),
    path("health/live/", views.live, name="live"),
    path("health/ready/", views.ready, name="ready"),
]
