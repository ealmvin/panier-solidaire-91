"""Refus par défaut (QR-05) : une vue sans profils déclarés renvoie 403."""

import pytest
from django.http import HttpResponse
from django.test import RequestFactory

from accounts.access import roles_allowed
from accounts.middleware import RoleAccessMiddleware


def _view(request):
    return HttpResponse("ok")


@pytest.fixture
def middleware():
    return RoleAccessMiddleware(lambda request: HttpResponse("ok"))


def _request(user):
    request = RequestFactory().get("/")
    request.user = user
    request.resolver_match = None
    return request


@pytest.mark.django_db
def test_view_without_declared_roles_is_refused(middleware, coordinator):
    response = middleware.process_view(_request(coordinator), _view, (), {})
    assert response.status_code == 403


@pytest.mark.django_db
def test_view_with_other_role_is_refused(middleware, merchant):
    view = roles_allowed("COORDINATOR")(lambda r: HttpResponse("ok"))
    assert middleware.process_view(_request(merchant), view, (), {}).status_code == 403


@pytest.mark.django_db
def test_view_with_matching_role_passes(middleware, merchant):
    view = roles_allowed("MERCHANT")(lambda r: HttpResponse("ok"))
    assert middleware.process_view(_request(merchant), view, (), {}) is None


@pytest.mark.django_db
def test_pending_organization_is_refused_when_approval_required(middleware, make_org, make_user):
    pending = make_org(status="PENDING")
    user = make_user("MERCHANT", pending)
    view = roles_allowed("MERCHANT", approved_organization=True)(lambda r: HttpResponse("ok"))
    response = middleware.process_view(_request(user), view, (), {})
    assert response.status_code == 403
    assert "en attente" in response.content.decode()


def test_roles_allowed_requires_at_least_one_role():
    with pytest.raises(ValueError):
        roles_allowed()
