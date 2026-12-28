from django.contrib import admin

from .models import Organization


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "status", "city", "created_at")
    list_filter = ("type", "status")
    search_fields = ("name", "city", "registration_number")
