from django.urls import path

from . import views

app_name = "lots"

urlpatterns = [
    path("commerce/lots/", views.merchant_lot_list, name="merchant_lot_list"),
    path("commerce/lots/nouveau/", views.declare, name="declare"),
    path("commerce/lots/nouveau/<int:step>/", views.declare, name="declare_step"),
    path("commerce/lots/<int:pk>/", views.merchant_lot_detail, name="merchant_lot_detail"),
    path("commerce/lots/<int:pk>/valeur/", views.confirm_value, name="confirm_value"),
    path("association/lots/", views.available_lot_list, name="available_lot_list"),
    path("association/lots/<int:pk>/reserver/", views.reserve, name="reserve"),
    path("association/reservations/", views.charity_reservations, name="charity_reservations"),
    path("association/reservations/<int:pk>/collecte/", views.collect, name="collect"),
    path("coordination/lots/", views.network_lot_list, name="network_lot_list"),
    path("coordination/lots/<int:pk>/", views.network_lot_detail, name="network_lot_detail"),
]
