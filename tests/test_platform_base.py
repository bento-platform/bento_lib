from typing import Any

import pytest

from bento_lib.auth.middleware.base import BaseAuthMiddleware
from bento_lib.auth.permissions import PERMISSIONS
from bento_lib.auth.resources import RESOURCE_EVERYTHING


class StubAuthMiddleware(BaseAuthMiddleware):
    def get_authz_header_value(self, request: Any) -> str | None:
        return request.get("Authorization")

    @staticmethod
    def mark_authz_done(request: Any) -> None:
        request["bento_determined_authz"] = True


@pytest.fixture
def disabled_authz(monkeypatch: pytest.MonkeyPatch) -> StubAuthMiddleware:
    authz = StubAuthMiddleware("https://bento-auth.local", enabled=False)

    def unexpected_request(*_args, **_kwargs):
        pytest.fail("Disabled auth must not call the authz service")

    monkeypatch.setattr(authz, "authz_post", unexpected_request)
    monkeypatch.setattr(authz, "async_authz_post", unexpected_request)

    return authz


def test_disabled_evaluate_returns_all_allowed(disabled_authz: StubAuthMiddleware):
    r = disabled_authz.evaluate({}, (RESOURCE_EVERYTHING, RESOURCE_EVERYTHING), PERMISSIONS)
    assert r == ((True,) * len(PERMISSIONS),) * 2


@pytest.mark.asyncio
async def test_disabled_async_evaluate_returns_all_allowed(disabled_authz: StubAuthMiddleware):
    r = await disabled_authz.async_evaluate({}, (RESOURCE_EVERYTHING, RESOURCE_EVERYTHING), PERMISSIONS)
    assert r == ((True,) * len(PERMISSIONS),) * 2
