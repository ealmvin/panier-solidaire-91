from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("inscription/", views.register, name="register"),
    path("inscription/envoyee/", views.registration_done, name="registration_done"),
]
