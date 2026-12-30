from django.urls import path

from . import views

app_name = "certificates"

urlpatterns = [
    path("coordination/attestations/", views.certificate_list, name="list"),
    path("coordination/attestations/nouvelle/", views.issue, name="issue"),
    path("coordination/attestations/<int:pk>/", views.detail, name="detail"),
    path("coordination/attestations/<int:pk>/pdf/", views.download, name="download"),
    path("coordination/attestations/<int:pk>/annuler/", views.cancel, name="cancel"),
]
