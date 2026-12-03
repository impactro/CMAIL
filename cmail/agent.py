"""Contas nomeadas, templates e gestão de e-mail pela API autenticada do CMAIL."""
from __future__ import annotations
import argparse
import base64
from datetime import datetime
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import format_datetime, make_msgid
import hashlib
import html
from html.parser import HTMLParser
import json
import mimetypes
from pathlib import Path
import re
import secrets
from urllib.parse import urlsplit

from .agent_state import digest, lock, now, private_path, read_json, require_confirmation, save_json

EMAIL = re.compile(r'[^\s@<>,;:"\x00-\x1f]+@[^\s@<>,;:"\x00-\x1f]+\.[^\s@<>,;:"\x00-\x1f]+')
FIELD = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


class SafeEmailHTML(HTMLParser):
    """Keep a small, formatting-focused HTML subset for template content."""
    ALLOWED = {"a", "b", "blockquote", "br", "div", "em", "h1", "h2", "h3",
               "i", "li", "ol", "p", "span", "strong", "u", "ul"}
    VOID = {"br"}
    SKIP = {"iframe", "object", "script", "style", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if self.skip_depth:
            if tag in self.SKIP:
                self.skip_depth += 1
            return
        if tag in self.SKIP:
            self.skip_depth = 1
            return
        if tag not in self.ALLOWED:
            return
        rendered_attrs = ""
        if tag == "a":
            href = next((value for name, value in attrs if name.lower() == "href"), None)
            if href:
                parsed = urlsplit(href.strip())
                if parsed.scheme.lower() in {"http", "https", "mailto"}:
                    rendered_attrs = ' href="' + html.escape(href.strip(), quote=True) + '"'
        self.parts.append(f"<{tag}{rendered_attrs}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in self.VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip_depth:
            if tag in self.SKIP:
                self.skip_depth -= 1
            return
        if tag in self.ALLOWED and tag not in self.VOID:
            self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.skip_depth:
            self.parts.append(html.escape(data, quote=False))

    def handle_entityref(self, name):
        if not self.skip_depth:
            self.parts.append(f"&amp;{html.escape(name)};")

    def handle_charref(self, name):
        if not self.skip_depth:
            self.parts.append(f"&amp;#{html.escape(name)};")


def sanitize_email_html(value):
    if not isinstance(value, str):
        raise ValueError("O conteúdo HTML deve ser texto.")
    parser = SafeEmailHTML()
    parser.feed(value)
    parser.close()
    return "".join(parser.parts)


class EmailText(HTMLParser):
    """Create a readable plain-text alternative from sanitized HTML."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"br", "div", "h1", "h2", "h3", "li", "p", "blockquote"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in {"div", "h1", "h2", "h3", "li", "p", "blockquote"}:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def plain_text_from_html(value):
    parser = EmailText()
    parser.feed(value)
    parser.close()
    return re.sub(r"\n{3,}", "\n\n", "".join(parser.parts)).strip()


def addresses(values):
    if not isinstance(values, list) or any(not isinstance(x, str) or not EMAIL.fullmatch(x.strip()) for x in values):
        raise ValueError("Destinatários inválidos.")
    return list(dict.fromkeys(x.strip().casefold() for x in values))


class Mail:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.config = read_json(self.root / "config/mail.local.json")
        self.base = private_path(self.root, self.config["stateDirectory"])
        self.clients = read_json(private_path(self.root, self.config["clientsFile"]))
        self.account_templates = read_json(self.root / self.config["templatesDirectory"] / "catalogo.json").get("accountTemplates", {})

    def account(self, alias):
        if alias not in self.config["accounts"]:
            raise ValueError("Conta ausente do cadastro local.")
        account = self.config["accounts"][alias]
        if account.get("provider") != "cmail":
            raise ValueError("Conta legada removida; configure este alias pelo CMAIL.")
        # Marca é dado portátil do catálogo; conexão continua exclusivamente privada.
        return {**account, **({"template": self.account_templates[alias]} if alias in self.account_templates else {})}

    def conversation_binding(self, conversation):
        if not conversation:
            return None
        from .host_context import context_for
        return context_for(self.root).binding(conversation)

    def validate_conversation(self, packet):
        if packet.get("conversationBinding"):
            from .host_context import context_for
            context_for(self.root).validate(packet)

    def cmail(self, account, *, manage=False):
        from cmail import Config, create_api
        api = create_api(Config.from_file(private_path(self.root, account["configFile"], ("config",))))
        capabilities = {"mail.read", "mail.send"}
        if manage:
            if not self.config.get("managementEnabled", False):
                raise PermissionError("Gestão de mensagens desabilitada na configuração administrativa.")
            capabilities.add("mail.manage")
        principal = api.principal_for_owner(account["ownerId"], frozenset(capabilities))
        if principal.email.casefold() != account["sender"].casefold():
            raise PermissionError("A conta vinculada no CMAIL diverge do remetente cadastrado.")
        return api, principal

    @staticmethod
    def native_payload(request, wire):
        """Traduz somente bytes já congelados; autenticação nunca vem do pedido."""
        mime = BytesParser(policy=policy.default).parsebytes(wire)
        payload = {"recipients": request["to"], "subject": request["subject"],
                   "body": request["body"]}
        if request.get('cc') or request.get('bcc'):
            payload.update(cc=request.get('cc', []), bcc=request.get('bcc', []))
        body = mime.get_body(preferencelist=("html",))
        if body:
            payload["bodyHtml"] = body.get_content()
        files = []
        for part in mime.iter_attachments():
            files.append({"name": part.get_filename(), "contentType": part.get_content_type(),
                          "contentBase64": base64.b64encode(part.get_payload(decode=True)).decode("ascii")})
        if files:
            payload["attachments"] = files
        return payload

    def status(self, alias=None):
        results = []
        for name in ([alias] if alias else self.config["accounts"]):
            account = self.account(name)
            row = {"account": name, "sender": account["sender"], "provider": account["provider"], "transmissionEnabled": self.config.get("transmissionEnabled", False)}
            try:
                if account["provider"] == "cmail":
                    api, principal = self.cmail(account)
                    observed = api.service.provider_for(principal).status()
                    if observed.get("account", "").casefold() != account["sender"].casefold():
                        raise PermissionError("Perfil da caixa diverge do remetente.")
                    row.update(authenticated=bool(observed.get("connected")),
                               formats=api.describe()["sendFormats"], route="cmail-native")
            except Exception as exc:
                row.update(authenticated=False, errorType=type(exc).__name__, error="Rever conexão/autorização da conta; detalhe sensível omitido.")
            results.append(row)
        return results

    def check_routes(self):
        """Conferência offline do cadastro; não autentica nem impõe gate fiscal."""
        rows = []
        for client, profile in self.clients.items():
            route = profile.get("mail", {})
            errors = []
            try:
                account = self.account(route.get("account"))
                if route.get("template") != account.get("template"):
                    errors.append("Template diverge da marca da conta.")
                if not addresses(route.get("to", [])):
                    errors.append("Destinatário de envio não cadastrado.")
                addresses(route.get("cc", []))
            except ValueError as exc:
                errors.append(str(exc))
            rows.append({"client": client, "account": route.get("account"), "valid": not errors, "errors": errors})
        return {"routes": rows, "allValid": all(row["valid"] for row in rows), "willSend": False}

    def messages(self, alias, limit=10, folder="INBOX"):
        account = self.account(alias)
        if account["provider"] != "cmail":
            raise ValueError("Leitura requer conta configurada no CMAIL nativo.")
        api, principal = self.cmail(account)
        if not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ValueError("Limite deve estar entre 1 e 50.")
        return {"account": alias, "folder": folder, "limit": limit, "messages": api.messages(principal, folder, limit)}

    def mailbox(self, alias, operation, *, folder="INBOX", identifier=None, query=None, limit=25):
        account = self.account(alias)
        if account["provider"] != "cmail":
            raise ValueError("Gestão requer conta configurada no CMAIL.")
        api, principal = self.cmail(account, manage=operation == "actions")
        if operation == "folders":
            value = api.folders(principal)
        elif operation == "read":
            if not identifier:
                raise ValueError("Mensagem obrigatória.")
            value = api.message(principal, folder, identifier)
            value = {key: val for key, val in value.items() if key not in {"bodyHtml", "inlineImages"}}
        elif operation == "search":
            if type(limit) is not int or not 1 <= limit <= 50:
                raise ValueError("Limite deve estar entre 1 e 50.")
            value = api.search_messages(principal, folder, query, limit)
        elif operation == "actions":
            value = api.message_actions(principal)
        else:
            raise ValueError("Operação de consulta desconhecida.")
        return {"account": alias, "folder": folder, "result": value}

    def prepare_manage(self, request):
        """Congela uma alteração recuperável; nenhum HTTP de escrita nesta etapa."""
        if set(request) - {"account", "action", "folder", "identifier", "destination", "conversationId"}:
            raise ValueError("Parâmetros de gestão inválidos.")
        action = request.get("action")
        key = {"trash": "trash", "move": "move", "mark_read": "setRead", "mark_unread": "setRead"}.get(action)
        if not key or not isinstance(request.get("identifier"), str) or not request["identifier"]:
            raise ValueError("Ação/mensagem inválida; exclusão definitiva não é oferecida.")
        alias = request.get("account")
        account = self.account(alias)
        api, principal = self.cmail(account, manage=True)
        if not api.message_actions(principal).get(key):
            raise ValueError("Ação não suportada pela conta autenticada.")
        folder = request.get("folder", "INBOX")
        if action == "move":
            if request.get("destination") not in {str(row["id"]) for row in api.folders(principal)}:
                raise ValueError("Destino não pertence às pastas da conta.")
        elif "destination" in request:
            raise ValueError("Destino só é permitido para mover.")
        message = api.message(principal, folder, request["identifier"])
        frozen = {**request, "folder": folder, "sender": account["sender"],
                  "subject": str(message.get("subject") or ""), "configHash": digest(account)}
        identifier = secrets.token_hex(12)
        packet = {"id": identifier, "kind": "manage", "createdAt": now(), "status": "prepared",
                  "request": frozen, "requestHash": digest(frozen), "confirmation": secrets.token_hex(16), "ready": True}
        packet["conversationBinding"] = self.conversation_binding(request.get("conversationId"))
        save_json(self.base / "prepared" / identifier / "packet.json", packet)
        return packet

    def execute_manage(self, identifier, confirmation):
        if not isinstance(identifier, str) or not identifier.isalnum():
            raise ValueError("Identificador inválido.")
        with lock(self.base / ".lock"):
            path = self.base / "prepared" / identifier / "packet.json"
            packet = read_json(path)
            require_confirmation(packet, confirmation, self.config.get("managementEnabled", False))
            if packet.get("kind") != "manage":
                raise ValueError("Prévia não é de gestão.")
            self.validate_conversation(packet)
            value = packet["request"]
            account = self.account(value["account"])
            if digest(account) != value["configHash"]:
                raise ValueError("Conta mudou depois da prévia.")
            api, principal = self.cmail(account, manage=True)
            packet["status"] = "started"
            save_json(path, packet)  # Não restaurar depois de timeout ou término do processo.
            try:
                if value["action"] == "trash":
                    result = api.trash_message(principal, value["identifier"], folder=value["folder"])
                elif value["action"] == "move":
                    result = api.move(principal, value["identifier"], value["destination"], folder=value["folder"])
                else:
                    result = api.set_read(principal, value["identifier"], value["action"] == "mark_read", folder=value["folder"])
                packet.update(status="completed", result=result)
            except Exception as exc:
                packet.update(status="uncertain", result={"uncertain": True, "errorType": type(exc).__name__})
            save_json(path, packet)
            return {"id": identifier, "status": packet["status"], "result": packet["result"]}

    def render(self, template, subject, body, fields=None):
        root = (self.root / self.config["templatesDirectory"]).resolve()
        if not root.is_relative_to(self.root):
            raise ValueError("Templates precisam pertencer ao agente.")
        catalogue = read_json(root / "catalogo.json")
        definition = catalogue["templates"][template]
        source = (root / definition["file"]).resolve()
        if not source.is_relative_to(root):
            raise ValueError("Template fora do catálogo.")
        if fields is not None and not isinstance(fields, dict):
            raise ValueError("Campos do template devem ser um objeto.")
        fields = fields or {}
        title = fields.get("title", subject)
        subtitle = fields.get("subtitle", "")
        final_phrase = fields.get("final_phrase", "")
        content_html = fields.get("content_html", fields.get("content"))
        if content_html is None or (content_html == "" and body):
            content_html = "<p>" + html.escape(body).replace("\n", "<br>\n") + "</p>" if body else ""
        content_html = sanitize_email_html(content_html)
        subtitle_html = ("<div style=\"margin-top:5px;\"><font face=\"Arial, Helvetica, sans-serif\" size=\"2\"><i>" +
                         html.escape(str(subtitle), quote=True) + "</i></font></div>") if subtitle else ""
        final_phrase_html = ("<div style=\"padding:12px 28px 8px 28px;\"><font face=\"Arial, Helvetica, sans-serif\" size=\"2\"><i>" +
                             html.escape(str(final_phrase), quote=True) + "</i></font></div>") if final_phrase else ""
        values = {**definition.get("defaults", {}), **fields, "title": title,
                  "subtitle": subtitle, "subtitle_html": subtitle_html,
                  "content_html": content_html, "body_html": content_html,
                  "final_phrase": final_phrase, "final_phrase_html": final_phrase_html,
                  "reply_quote_html": sanitize_email_html(str(fields.get("reply_quote_html", "")))}
        def replace(match):
            key = match[1]
            if key not in values:
                raise ValueError("Campo do template ausente: " + key)
            return str(values[key]) if key in {"body_html", "content_html", "subtitle_html", "final_phrase_html", "reply_quote_html"} else html.escape(str(values[key]), quote=True)
        rendered = FIELD.sub(replace, source.read_text(encoding="utf-8-sig"))
        if "cid:" in rendered.lower():
            raise ValueError("Este template precisa de imagens CID não cadastradas.")
        return rendered

    def prepare(self, request):
        route = self.clients[request["client"]]["mail"] if request.get("client") else {}
        alias = request.get("account", route.get("account"))
        if route and alias != route["account"]:
            raise ValueError("Conta diverge do cadastro do cliente; revisar a rota antes de preparar.")
        account = self.account(alias)
        recipients = addresses(request.get("to", route.get("to", [])))
        cc = addresses(request.get("cc", route.get("cc", [])))
        bcc = addresses(request.get("bcc", route.get("bcc", [])))
        if cc or bcc:
            from cmail import normalize_recipient_groups
            recipients, cc, bcc = normalize_recipient_groups(recipients, cc, bcc)
        if bcc and account['provider'] != 'cmail':
            raise ValueError('Bcc requer a conta configurada no CMAIL nativo.')
        if not recipients:
            raise ValueError("Destinatário obrigatório.")
        body = request.get("body", "")
        if not isinstance(body, str):
            raise ValueError("Corpo deve ser texto.")
        request_fields = request.get("fields") or {}
        if not isinstance(request_fields, dict):
            raise ValueError("Campos do template devem ser um objeto.")
        fields = {**request_fields}
        for key in ("title", "subtitle", "content", "content_html", "final_phrase"):
            if key in request:
                fields[key] = request[key]
        if "content" in fields and "content_html" not in fields:
            fields["content_html"] = fields["content"]
        title = fields.get("title", "")
        subtitle = fields.get("subtitle", "")
        explicit_subject = request.get("subject", "")
        subject = explicit_subject or " — ".join(value.strip() for value in (title, subtitle) if isinstance(value, str) and value.strip())
        if not isinstance(subject, str) or not subject.strip() or any(ord(c) < 32 for c in subject):
            raise ValueError("Assunto inválido.")
        for key in ("title", "subtitle", "final_phrase"):
            if key in fields and not isinstance(fields[key], str):
                raise ValueError(f"{key} deve ser texto.")
        content_html = fields.get("content_html", fields.get("content"))
        if content_html is not None and not isinstance(content_html, str):
            raise ValueError("content_html deve ser texto.")
        if not body and content_html is None:
            fields["content_html"] = ""
        template = request.get("template", route.get("template", "crania"))
        if account.get("template"):
            if request.get("template", account["template"]) != account["template"]:
                raise ValueError("Template diverge da marca fixa da conta.")
            template = account["template"]
        fields = {"main_recipient_name": "Equipe", "sender_email": account["sender"], **fields}
        rendered = self.render(template, subject, body, fields)
        plain_content = body.strip() if body.strip() else plain_text_from_html(sanitize_email_html(fields.get("content_html", "")))
        plain_parts = [str(fields.get("subtitle", "")).strip(), plain_content, str(fields.get("final_phrase", "")).strip()]
        plain_body = "\n\n".join(part for part in plain_parts if part)
        message = EmailMessage(policy=policy.SMTP)
        message["From"] = account["sender"]; message["To"] = ", ".join(recipients)
        if cc: message["Cc"] = ", ".join(cc)
        message["Subject"] = subject; message["Date"] = format_datetime(datetime.now().astimezone())
        message["Message-ID"] = make_msgid(domain=account["sender"].split("@")[1])
        message.set_content(plain_body); message.add_alternative(rendered, subtype="html")
        attachments = []; names = set()
        files = request.get("attachments", [])
        if not isinstance(files, list) or any(not isinstance(name, str) for name in files):
            raise ValueError("Anexos devem ser uma lista de caminhos locais.")
        for filename in files:
            path = private_path(self.root, filename, ("outputs", "data", "temp"))
            if path.name in names: raise ValueError("Anexos com nome repetido.")
            names.add(path.name); raw = path.read_bytes()
            kind = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            main, sub = kind.split("/", 1)
            message.add_attachment(raw, maintype=main, subtype=sub, filename=path.name)
            attachments.append({"name": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
        identifier = secrets.token_hex(12)
        directory = self.base / "prepared" / identifier; directory.mkdir(parents=True)
        eml = message.as_bytes(); (directory / "message.eml").write_bytes(eml)
        (directory / "preview.html").write_text(rendered, encoding="utf-8")
        frozen = {"account": alias, "sender": account["sender"], "provider": account["provider"], "to": recipients, "cc": cc, "bcc": bcc,
                  "subject": subject, "title": fields.get("title", subject), "subtitle": fields.get("subtitle", ""),
                  "body": plain_body, "contentHtml": sanitize_email_html(fields.get("content_html", "")),
                  "finalPhrase": fields.get("final_phrase", ""), "template": template, "attachments": attachments,
                  "messageSha256": hashlib.sha256(eml).hexdigest(), "configHash": digest(account)}
        packet = {"id": identifier, "createdAt": now(), "status": "prepared", "request": frozen, "requestHash": digest(frozen), "confirmation": secrets.token_urlsafe(24)}
        packet["conversationBinding"] = self.conversation_binding(request.get("conversationId"))
        packet['ready'] = True
        if account['provider'] == 'cmail' and (cc or bcc):
            from cmail import CmailApi
            formats = CmailApi.describe().get('sendFormats', {})
            packet['ready'] = formats.get('cc') is True and formats.get('bcc') is True
        if not packet["ready"]:
            packet["blocker"] = "CMAIL instalado sem suporte a Cc/Bcc. Atualize o componente; nenhum destinatário será omitido."
        save_json(directory / "packet.json", packet)
        return {**packet, "previewHtml": str(directory / "preview.html"), "mimeFile": str(directory / "message.eml"), "transmissionEnabled": self.config.get("transmissionEnabled", False)}

    def execute(self, identifier, confirmation):
        if not identifier.isalnum(): raise ValueError("Identificador inválido.")
        with lock(self.base / ".lock"):
            directory = self.base / "prepared" / identifier
            packet = read_json(directory / "packet.json")
            require_confirmation(packet, confirmation, self.config.get("transmissionEnabled", False))
            if packet.get("kind") == "manage":
                raise ValueError("Use execute-manage para a prévia de gestão.")
            if not packet["ready"]: raise ValueError(packet["blocker"])
            request = packet["request"]; account = self.account(request["account"])
            self.validate_conversation(packet)
            if request.get("configHash") != digest(account):
                raise ValueError("A configuração da conta mudou; prepare novamente.")
            if account.get("template") and request.get("template") != account["template"]:
                raise ValueError("A marca da conta mudou; prepare novamente.")
            if account['provider'] == 'cmail' and (request.get('cc') or request.get('bcc')):
                from cmail import CmailApi
                formats = CmailApi.describe().get('sendFormats', {})
                if formats.get('cc') is not True or formats.get('bcc') is not True:
                    raise ValueError('CMAIL instalado sem suporte a Cc/Bcc; preparar novamente após atualização.')
            if account["sender"] != request["sender"] or account["provider"] != request["provider"]:
                raise ValueError("Rota/remetente mudaram; preparar novamente.")
            wire = (directory / "message.eml").read_bytes()
            if hashlib.sha256(wire).hexdigest() != request["messageSha256"]:
                raise ValueError("A mensagem/anexos mudaram depois da prévia.")
            packet["status"] = "started"; save_json(directory / "packet.json", packet)
            try:
                if account["provider"] == "cmail":
                    api, principal = self.cmail(account)
                    payload = self.native_payload(request, wire)
                    native = api.prepare_send(principal, payload)
                    packet["nativeDraftId"] = native["draftId"]
                    save_json(directory / "packet.json", packet)
                    if 'cc' in payload or 'bcc' in payload:
                        snapshot = native.get('preview', {})
                        if any(snapshot.get(k) != payload[k] for k in ('recipients', 'cc', 'bcc')):
                            raise ValueError('A prévia nativa não preservou Para/Cc/Bcc; execução bloqueada.')
                    result = api.execute_send(principal, native["draftId"], native["confirmationToken"])
                packet.update(status="accepted" if result.get("accepted") else "partial", result=result)
            except Exception as exc:
                packet.update(status="uncertain", result={"accepted": False, "uncertain": True, "errorType": type(exc).__name__})
            save_json(directory / "packet.json", packet)
            return {"id": identifier, "status": packet["status"], "result": packet["result"]}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "check-routes", "list", "folders", "search", "read", "actions", "prepare-manage", "execute-manage", "prepare", "execute"])
    parser.add_argument("--agent-root", type=Path, default=Path.cwd())
    parser.add_argument("--account"); parser.add_argument("--input-json"); parser.add_argument("--id"); parser.add_argument("--confirmation")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--folder", default="INBOX"); parser.add_argument("--query")
    args = parser.parse_args(argv)
    try:
        tool = Mail(args.agent_root)
        if args.action == "status": result = tool.status(args.account)
        elif args.action == "check-routes": result = tool.check_routes()
        elif args.action == "list": result = tool.messages(args.account, args.limit, args.folder)
        elif args.action in {"folders", "search", "read", "actions"}:
            result = tool.mailbox(args.account, args.action, folder=args.folder, identifier=args.id, query=args.query, limit=args.limit)
        elif args.action == "prepare-manage": result = tool.prepare_manage(read_json(private_path(tool.root, args.input_json, ("temp",))))
        elif args.action == "execute-manage": result = tool.execute_manage(args.id, args.confirmation)
        elif args.action == "prepare": result = tool.prepare(read_json(private_path(tool.root, args.input_json, ("temp",))))
        else: result = tool.execute(args.id, args.confirmation)
        print(json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"ok": False, "errorType": type(exc).__name__, "error": str(exc) if isinstance(exc, (ValueError, PermissionError)) else "Operação indisponível; detalhes privados omitidos."}, ensure_ascii=False))
        raise SystemExit(1)


if __name__ == "__main__": main()
