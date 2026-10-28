from django.urls import path

from .views import MeView, MyProfileView, RegisterView

urlpatterns = [
    path("register/", RegisterView.as_view(), name="patient-register"),  # same route as today; doctors may register too
    path("me/", MeView.as_view(), name="current-user"),
    path("me/profile/", MyProfileView.as_view(), name="my-profile"),
]
