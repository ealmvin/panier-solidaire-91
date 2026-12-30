from django.urls import path

from . import views

app_name = "organizations"

urlpatterns = [
    path("inscription/", views.register, name="register"),
    path("inscription/envoyee/", views.registration_done, name="registration_done"),
    path("coordination/inscriptions/", views.pending_list, name="pending_list"),
    path("coordination/inscriptions/<int:pk>/", views.review, name="review"),
    path("coordination/commerces/<int:pk>/identite/", views.donor_identity, name="donor_identity"),
]
