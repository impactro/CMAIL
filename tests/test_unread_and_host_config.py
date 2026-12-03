from unittest.mock import Mock, patch

from cmail.gmail import GmailProvider
from cmail.__main__ import main
from helpers import config


def test_named_cli_uses_consumer_working_directory(tmp_path, monkeypatch, capsys):
    from cmail.agent import main as named_main
    monkeypatch.chdir(tmp_path)
    with patch('cmail.agent.Mail') as mailbox:
        mailbox.return_value.status.return_value = []
        named_main(['status', '--account', 'primary'])
        mailbox.assert_called_once_with(tmp_path)


def test_label_counts_are_fetched_instead_of_fabricating_zero():
    provider = GmailProvider(Mock(), "identity")
    provider._call = Mock(side_effect=[
        {"labels": [{"id": "INBOX", "name": "INBOX"}]},
        {"id": "INBOX", "name": "INBOX", "messagesUnread": 7}])
    assert provider.folders()[0]["unread"] == 7
    provider._call.assert_called_with("GET", "/labels/INBOX")


def test_status_loads_explicit_host_config_without_parsing_agent_env(tmp_path, monkeypatch):
    selected = config(tmp_path)
    (tmp_path / '.env').write_text('CA_STORAGE_MODE=sqlite\nOTHER=host\n', encoding='utf-8')
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('CMAIL_CONFIG_FILE', str(selected.config_file))
    with patch('cmail.__main__.Config.load', side_effect=AssertionError('wrong loader')):
        assert main(['status', '--from-host']) == 0
