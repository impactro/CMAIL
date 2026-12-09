"""Renovação sintética; não acessa Google, tokens reais ou contas do host."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from cmail.auth import AuthenticationError
from cmail.google_auth import GoogleAuthService


def auth_for(status, response):
    auth = object.__new__(GoogleAuthService)
    auth.store = Mock()
    auth.store.connection.return_value = {"status": "authorized"}
    auth.config = SimpleNamespace(google_client_id="fixture", google_client_secret=lambda: "fixture")
    auth.requester = Mock(return_value=(status, response))
    token = Mock()
    token.load.return_value = {"expires_at": 0, "refresh_token": "fixture-refresh", "scope": "gmail.modify"}
    auth._token_file = Mock(return_value=token)
    return auth, token


@pytest.mark.parametrize("status,response,reason", [
    (429, {"error": "rate_limit_exceeded"}, "refresh-rate-limit"),
    (500, {"error": "server_error"}, "refresh-service"),
    (503, {"error": "temporarily_unavailable", "error_description": "SECRET"}, "refresh-service"),
    (400, {"error": "invalid_client"}, "refresh-client"),
    (401, {"error": "unauthorized_client"}, "refresh-client"),
    (200, {}, "refresh-response"),
    (200, {"access_token": 123}, "refresh-response"),
    (502, [], "refresh-service"),
    (400, {"error": {"unexpected": "SECRET"}}, "refresh-response"),
])
def test_non_grant_failure_preserves_authorization_without_retry(status, response, reason):
    auth, token = auth_for(status, response)
    with pytest.raises(AuthenticationError) as failure:
        auth.access_token("fixture")
    assert failure.value.requires_reconnect is False
    assert "SECRET" not in str(failure.value)
    auth.store.set_connection_status.assert_called_once_with("fixture", "authorized", reason)
    auth.requester.assert_called_once()
    token.save.assert_not_called()


def test_invalid_grant_requires_explicit_reconnect_and_preserves_token_file():
    auth, token = auth_for(400, {"error": "invalid_grant", "error_description": "SECRET"})
    with pytest.raises(AuthenticationError) as failure:
        auth.access_token("fixture")
    assert failure.value.requires_reconnect is True
    assert "SECRET" not in str(failure.value)
    auth.store.set_connection_status.assert_called_once_with("fixture", "reauthorize", "refresh-invalid-grant")
    token.save.assert_not_called()
    token.delete.assert_not_called()


def test_transport_failure_preserves_grant():
    auth, token = auth_for(0, {})
    auth.requester.side_effect = AuthenticationError("SECRET network error")
    with pytest.raises(AuthenticationError) as failure:
        auth.access_token("fixture")
    assert failure.value.requires_reconnect is False
    assert "SECRET" not in str(failure.value)
    auth.store.set_connection_status.assert_called_once_with("fixture", "authorized", "refresh-transport")
    token.save.assert_not_called()


def test_success_preserves_refresh_token_and_clears_diagnostic():
    auth, token = auth_for(200, {"access_token": "fixture-access", "expires_in": 3600})
    assert auth.access_token("fixture") == "fixture-access"
    saved = token.save.call_args.args[0]
    assert saved["refresh_token"] == "fixture-refresh"
    assert saved["scope"] == "gmail.modify"
    auth.store.set_connection_status.assert_called_once_with("fixture", "authorized")


def test_existing_reauthorize_state_does_not_silently_reopen_grant():
    auth, token = auth_for(200, {"access_token": "fixture-access"})
    auth.store.connection.return_value = {"status": "reauthorize"}
    with pytest.raises(AuthenticationError) as failure:
        auth.access_token("fixture")
    assert failure.value.requires_reconnect is True
    auth.requester.assert_not_called()
    token.save.assert_not_called()
