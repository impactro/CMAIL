"""Calendário Graph com consentimento próprio; reutiliza o provedor existente."""
from ..api import CmailApi
from ..auth import MicrosoftAuthService
from ..service import MailService
from ..store import Store

SCOPES = ("Calendars.ReadWrite", "User.Read", "email")


def create_api(config):
    """Config Microsoft e state.directory exclusivos desta conexão Calendar."""
    if config.mode != "microsoft":
        raise ValueError("Calendário Microsoft exige Graph OAuth; IMAP não oferece calendário.")
    auth = MicrosoftAuthService(config, Store(config.state_dir), scopes=SCOPES)
    return CmailApi(MailService(config, auth=auth))
