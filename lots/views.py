from decimal import Decimal

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.formats import number_format
from django.views.decorators.http import require_POST

from accounts.access import roles_allowed
from accounts.models import Role

from .forms import STEP_TITLES, STEPS, CollectForm, ConfirmValueForm, LotFilterForm
from .models import ExpiryType, FoodCategory, Lot, QuantityUnit, Reservation, ReservationStatus, StorageType
from .services import (
    LotValidationError,
    ReservationError,
    ValueConfirmationError,
    available_lots_for,
    collect_reservation,
    confirm_lot_value,
    declare_lot,
    last_lot_initial,
    network_lots,
    reserve_lot,
    with_current_reservation,
)

DRAFT_KEY = "lot_draft"


def _draft(request) -> dict:
    return request.session.get(DRAFT_KEY, {})


def _bound_step(draft: dict, step: int):
    return STEPS[step](data=draft.get(str(step)))


@roles_allowed(Role.MERCHANT, approved_organization=True)
def declare(request, step=1):
    """F-01 / UC-COM-01 : déclarer un lot en trois écrans, préremplis depuis le dernier lot."""
    if step not in STEPS:  # B-07 : l'adresse accepte tout entier
        raise Http404("Étape inconnue")
    draft = _draft(request)
    if step == 1 and request.method == "GET" and "reprendre" not in request.GET:
        draft = {}
        request.session[DRAFT_KEY] = draft
    for previous in range(1, step):
        if str(previous) not in draft or not _bound_step(draft, previous).is_valid():
            return redirect("lots:declare_step", step=previous) if previous > 1 else redirect("lots:declare")

    form_class = STEPS[step]
    if request.method == "POST":
        form = form_class(data=request.POST)
        if form.is_valid():
            draft[str(step)] = {name: request.POST.get(name, "") for name in form.fields}
            request.session[DRAFT_KEY] = draft
            if step < len(STEPS):
                return redirect("lots:declare_step", step=step + 1)
            return _create_lot(request, draft, form)
    elif str(step) in draft:
        form = _bound_step(draft, step)
    else:
        initial = last_lot_initial(request.user.organization)
        form = form_class(initial={name: initial[name] for name in form_class.base_fields if name in initial})

    return _render_step(request, form, step, draft)


def _summary(draft: dict) -> dict:
    """Récapitulatif lisible des écrans 1 et 2, affiché sur l'écran 3."""
    what, storage = _bound_step(draft, 1), _bound_step(draft, 2)
    what.is_valid()
    storage.is_valid()
    w, s = what.cleaned_data, storage.cleaned_data
    storage_label = StorageType(s["storage_type"]).label
    return {
        # B-06 : number_format écrit la virgule française, un f-string écrit un point.
        "what": f"{w['description']} – {w['quantity']} {QuantityUnit(w['unit']).label} · "
        f"{number_format(w['weight_kg'].normalize())} kg · {number_format(w['declared_value'], 2)} €",
        "category": FoodCategory(w["category"]).label,
        # B-03 : seule l'initiale passe en minuscule, « °C » doit rester intact.
        "storage": storage_label[0].lower() + storage_label[1:],
        "expiry": f"{'DLC' if s['expiry_type'] == ExpiryType.USE_BY else 'DDM'} le {s['expiry_date']:%d/%m/%Y}",
    }


def _render_step(request, form, step, draft):
    context = {"form": form, "step": step, "steps": len(STEPS), "title": STEP_TITLES[step]}
    if step == len(STEPS):
        context["summary"] = _summary(draft)
    return render(request, "lots/declare.html", context)


def _create_lot(request, draft, last_form):
    data = {}
    for step in STEPS:
        bound = _bound_step(draft, step)
        bound.is_valid()
        data.update(bound.cleaned_data)
    data["declared_value_cents"] = int(data.pop("declared_value") * 100)
    try:
        lot = declare_lot(request.user, **data)
    except LotValidationError as error:
        last_form.add_error(error.field, str(error))
        return _render_step(request, last_form, len(STEPS), draft)
    request.session.pop(DRAFT_KEY, None)
    messages.success(request, f"Lot « {lot.description} » déclaré : il est proposé aux associations.")
    return redirect("lots:merchant_lot_list")


def _merchant_lots(request):
    return with_current_reservation(Lot.objects.filter(merchant=request.user.organization))


@roles_allowed(Role.MERCHANT, approved_organization=True)
def merchant_lot_list(request):
    """F-02 / UC-COM-02 : suivre mes lots."""
    return render(request, "lots/merchant_lot_list.html", {"lots": _merchant_lots(request)})


@roles_allowed(Role.MERCHANT, approved_organization=True)
def merchant_lot_detail(request, pk):
    """F-02 : détail d'un lot du commerce et son historique."""
    lot = get_object_or_404(_merchant_lots(request), pk=pk)
    return render(request, "lots/merchant_lot_detail.html", {"lot": lot, "events": lot.events.select_related("actor")})


@roles_allowed(Role.MERCHANT, approved_organization=True)
def confirm_value(request, pk):
    """F-10 / RG-09 : confirmer la valeur d'un lot dont le poids collecté diffère du poids déclaré."""
    reservation = get_object_or_404(
        Reservation.objects.select_related("lot", "charity"),
        lot=pk,
        lot__merchant=request.user.organization,
        status=ReservationStatus.COMPLETED,
    )
    lot = reservation.lot
    proposed = lot.confirmed_value_cents if lot.confirmed_value_cents is not None else reservation.prorata_value_cents
    form = ConfirmValueForm(
        request.POST or None, initial={"value": (Decimal(proposed) / 100).quantize(Decimal("0.01"))}
    )
    if request.method == "POST" and form.is_valid():
        try:
            confirm_lot_value(lot, request.user, int(form.cleaned_data["value"] * 100))
        except ValueConfirmationError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"Valeur de « {lot.description} » confirmée. Merci !")
        return redirect("lots:merchant_lot_detail", pk=lot.pk)
    return render(request, "lots/confirm_value.html", {"form": form, "lot": lot, "reservation": reservation})


@roles_allowed(Role.CHARITY, approved_organization=True)
def available_lot_list(request):
    """F-04 / UC-ASSO-01 : consulter les lots disponibles compatibles avec notre équipement."""
    organization = request.user.organization
    context = {"lots": available_lots_for(organization), "organization": organization}
    return render(request, "lots/available_lot_list.html", context)


@roles_allowed(Role.CHARITY, approved_organization=True)
@require_POST
def reserve(request, pk):
    """F-05 / UC-ASSO-02 : réserver un lot en un geste."""
    lot = get_object_or_404(Lot, pk=pk)
    try:
        reserve_lot(lot, request.user)
    except ReservationError as error:
        messages.error(request, str(error))
        return redirect("lots:available_lot_list")
    messages.success(request, f"Lot « {lot.description} » réservé : il vous attend chez {lot.merchant.name}.")
    return redirect("lots:charity_reservations")


@roles_allowed(Role.CHARITY, approved_organization=True)
def charity_reservations(request):
    """F-05 : réservations en cours de mon association, la plus urgente d'abord."""
    reservations = Reservation.objects.filter(charity=request.user.organization).select_related("lot__merchant")
    active = reservations.filter(status=ReservationStatus.ACTIVE).order_by("lot__pickup_end")
    completed = reservations.filter(status=ReservationStatus.COMPLETED).order_by("-collected_at")[:10]
    return render(request, "lots/charity_reservations.html", {"active": active, "completed": completed})


@roles_allowed(Role.CHARITY, approved_organization=True)
def collect(request, pk):
    """F-06 / UC-ASSO-03 : confirmer la collecte sur place, poids réel prérempli avec l'estimation."""
    reservation = get_object_or_404(
        Reservation.objects.select_related("lot__merchant"), pk=pk, charity=request.user.organization
    )
    if reservation.status != ReservationStatus.ACTIVE:
        messages.error(request, "Cette réservation n'est plus à collecter.")
        return redirect("lots:charity_reservations")
    lot = reservation.lot
    form = CollectForm(request.POST or None, initial={"collected_weight_kg": lot.weight_kg.normalize()})
    if request.method == "POST" and form.is_valid():
        try:
            collect_reservation(reservation, request.user, form.cleaned_data["collected_weight_kg"])
        except ReservationError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"Collecte de « {lot.description} » confirmée. Merci !")
        return redirect("lots:charity_reservations")
    return render(request, "lots/collect.html", {"form": form, "lot": lot})


LOTS_PER_PAGE = 50


@roles_allowed(Role.COORDINATOR)
def network_lot_list(request):
    """F-09 / UC-COORD-02 : suivre l'ensemble des lots, filtrés par statut, commerce, association et période."""
    form = LotFilterForm(request.GET)
    lots = network_lots(**form.cleaned_data) if form.is_valid() else Lot.objects.none()
    page = Paginator(lots, LOTS_PER_PAGE).get_page(request.GET.get("page"))
    return render(request, "lots/network_lot_list.html", {"form": form, "page": page})


@roles_allowed(Role.COORDINATOR)
def network_lot_detail(request, pk):
    """F-09 : détail d'un lot du réseau et son historique LotEvent."""
    lot = get_object_or_404(network_lots(), pk=pk)
    return render(request, "lots/network_lot_detail.html", {"lot": lot, "events": lot.events.select_related("actor")})
