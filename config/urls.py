from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("accounts.urls")),
    path("", include("organizations.urls")),
    path("", include("lots.urls")),
    path("", include("certificates.urls")),
]
