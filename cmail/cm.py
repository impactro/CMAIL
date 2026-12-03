"""Descritor CM 2 do CMAIL."""

from pathlib import Path

from . import __version__


def describe() -> dict[str, object]:
    root = Path(__file__).resolve().parent / "skills"

    def skill(name: str) -> Path:
        return (root / name / "SKILL.md").resolve()

    return {
        "id": "cmail", "contractVersion": 2, "version": __version__, "pythonModule": "cmail",
        "description": "Webmail independente com Microsoft SSO/Graph, API Python, listas e envio confirmado.",
        "skillGroups": [
            {"id": "calendar", "name": "Calendário", "description": "Google e Graph com autorização própria.",
             "skills": [{"path": skill("gerir-calendario"), "operations": ["google-calendar", "calendar"]}]},
            {"id": "google-content", "name": "Conteúdo Google", "description": "Drive, Docs, Sheets e Slides pela API autenticada do host.",
             "skills": [{"path": skill("google-content"), "operations": ["google-content-contract", "google-content-read", "google-content-prepare", "google-content-execute"]}]},
            {"id": "webmail", "name": "Webmail", "description": "Consulta e gestão de conta, pastas e mensagens.",
             "skills": [
                 {"path": skill("consultar-email"), "operations": ["agent-mail", "check-config", "status", "list-folders", "list-messages", "manage-messages", "attachments", "calendar", "serve"]},
                 {"path": skill("consultar-pessoas"), "operations": ["contacts"]},
             ]},
            {"id": "mailing", "name": "Listas e disparos", "description": "Gestão local de listas e envio com confirmação.",
             "skills": [{"path": skill("gerir-listas-email"), "operations": ["lists"]},
                        {"path": skill("enviar-email"), "operations": ["agent-mail", "send-prepare", "send-execute"]}]},
        ],
        "operations": {
            "google-calendar": {"description": "Google Agenda: estado privado separado, eventos, disponibilidade e convites autorizados.", "argv": ["calendar"], "effects": ["read-files", "write-files", "network-read", "external-write-with-confirmation"]},
            "agent-mail": {"description": "Contas nomeadas do host: python -m cmail.agent, sem ler o .env do agente. Selecionar --account explicitamente.", "argv": ["agent"], "effects": ["read-files", "write-files", "network-read", "external-write-with-confirmation"]},
            "google-content-read": {"description": "Consulta conteúdo Google pela API autenticada do host; sem CLI de identidade.", "argv": [], "effects": ["read-files", "network-read"]},
            "google-content-prepare": {"description": "Prepara alteração Google local vinculada ao proprietário, sem HTTP de escrita.", "argv": [], "effects": ["read-files", "write-files"]},
            "google-content-execute": {"description": "Executa prévia Google com confirmação específica pela API autenticada; sem repetição.", "argv": [], "effects": ["read-files", "write-files", "network-and-external-write-with-execute"]},
            "google-content-contract": {"description": "Contrato e allowlist de conteúdo Google. Execução somente pela API com Principal autenticado.", "argv": ["google-content-contract"], "effects": []},
            "check-config": {"description": "Valida referências sem abrir conexão.", "argv": ["check-config", "--from-host"], "effects": []},
            "status": {"description": "Mostra configuração e estado local.", "argv": ["status", "--from-host"], "effects": ["read-files"]},
            "list-folders": {"description": "Lista pastas da conta configurada.", "argv": ["list-folders", "--from-host"], "effects": ["read-files", "network-read"]},
            "list-messages": {"description": "Lista mensagens sem executar ação externa.", "argv": ["list-messages", "--from-host"], "effects": ["read-files", "network-read"]},
            "manage-messages": {"description": "Marca, move ou envia mensagens à lixeira pela API; confirmação pertence ao host autenticado.", "argv": [], "effects": ["read-files", "network-read", "external-write-with-confirmation"]},
            "attachments": {"description": "Lista e obtém anexos da conta autenticada.", "argv": [], "effects": ["read-files", "network-read"]},
            "contacts": {"description": "Consulta contatos e diretório da conta autenticada.", "argv": [], "effects": ["read-files", "network-read"]},
            "calendar": {"description": "Consulta e gere agenda com confirmação para alterações.", "argv": [], "effects": ["read-files", "network-read", "network-and-external-write-with-execute"]},
            "lists": {"description": "Lista ou atualiza listas locais de destinatários.", "argv": ["lists"], "effects": ["read-files", "write-files"]},
            "send-prepare": {"description": "Cria prévia e confirmação de envio, sem enviar.", "argv": ["send-prepare"], "effects": ["read-files", "write-files"]},
            "send-execute": {"description": "Envia um rascunho confirmado e não repete falha incerta.", "argv": ["send-execute"], "effects": ["read-files", "write-files", "network-and-external-write-with-execute"]},
            "serve": {"description": "Abre webmail FastAPI exclusivamente local.", "argv": ["serve"], "effects": ["network-listen:loopback", "read-files", "write-files", "network-read", "external-write-with-confirmation"]},
        },
    }
