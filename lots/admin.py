from django.contrib import admin

from .models import Lot, LotEvent, Reservation


class LotEventInline(admin.TabularInline):
    model = LotEvent
    extra = 0
    can_delete = False
    readonly_fields = ("from_status", "to_status", "actor", "created_at")


@admin.register(Lot)
class LotAdmin(admin.ModelAdmin):
    list_display = ("id", "merchant", "category", "status", "pickup_end")
    list_filter = ("status", "category", "storage_type")
    readonly_fields = ("status",)
    inlines = [LotEventInline]


admin.site.register(Reservation)
