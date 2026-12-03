from dataclasses import replace
from unittest.mock import Mock

from cmail.auth import MicrosoftAuthService, MAIL_SCOPES
from cmail.calendar.microsoft import SCOPES, create_api
from cmail.store import Store
from helpers import config


def test_calendar_consent_does_not_request_mail_permissions(tmp_path):
    selected = replace(config(tmp_path), mode='microsoft')
    client = Mock()
    client.initiate_auth_code_flow.side_effect = lambda **kw: {'state': kw['state'], 'auth_uri': 'https://login.microsoftonline.com/authorize'}
    auth = MicrosoftAuthService(selected, Store(selected.state_dir),
                                scopes=SCOPES, client_factory=lambda *a: client)
    auth.begin('owner')
    requested = client.initiate_auth_code_flow.call_args.kwargs['scopes']
    assert requested == list(SCOPES)
    assert not any(scope.startswith('Mail.') for scope in requested)
    assert 'Mail.ReadWrite' in MAIL_SCOPES  # Fluxo de e-mail anterior preservado.


def test_calendar_factory_reuses_graph_with_separate_auth_profile(tmp_path):
    selected = replace(config(tmp_path), mode='microsoft')
    api = create_api(selected)
    assert api.service.auth.scopes == SCOPES
    assert api.service.config.state_dir == selected.state_dir
