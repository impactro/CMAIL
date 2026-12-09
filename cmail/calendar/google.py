"""Google Agenda do CMAIL, com autorização independente, protegida no usuário Windows."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from calendar import monthrange
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo


STATE_DIRECTORY = os.environ.get("CMAIL_CALENDAR_STATE_DIR", "")
UTC = timezone.utc
TIMEZONE = "America/Sao_Paulo"
SCOPES = (
    "https://www.googleapis.com/auth/calendar.events.owned",
    "https://www.googleapis.com/auth/calendar.events.freebusy",
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
)
PRIMARY = "primary"
WEEKDAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


def local_directory():
    if not STATE_DIRECTORY:
        raise ValueError("Informe --state-dir ou CMAIL_CALENDAR_STATE_DIR; autorização é independente do e-mail.")
    return Path(STATE_DIRECTORY).expanduser().resolve()


def authorize(client_file, expected_email):
    from google.auth.transport.requests import AuthorizedSession
    from google_auth_oauthlib.flow import InstalledAppFlow
    import win32crypt

    directory = local_directory()
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / "google-calendar.dpapi"
    flow = InstalledAppFlow.from_client_secrets_file(
        str(client_file), SCOPES, autogenerate_code_verifier=True
    )
    credentials = flow.run_local_server(
        host="localhost", port=8765, prompt="consent", timeout_seconds=180,
        authorization_prompt_message=None,
        success_message="Você pode fechar esta janela e voltar ao terminal.",
    )
    with AuthorizedSession(credentials) as session:
        response = session.get("https://openidconnect.googleapis.com/v1/userinfo", timeout=15)
        response.raise_for_status()
        identity = response.json()
    if identity.get("email", "").casefold() != expected_email.strip().casefold() or not identity.get("email_verified"):
        raise ValueError("A conta autorizada não é a conta esperada.")
    if not credentials.refresh_token:
        raise ValueError("O Google não retornou autorização renovável.")
    check_access(calendar_service(credentials))
    protected = win32crypt.CryptProtectData(
        credentials.to_json().encode("utf-8"), "CMAIL Google Agenda", None, None, None, 1
    )
    with NamedTemporaryFile(dir=directory, delete=False) as staged:
        staged_path = Path(staged.name)
    try:
        with staged_path.open("wb") as staged:
            staged.write(protected)
            staged.flush()
            os.fsync(staged.fileno())
        staged_path.replace(destination)
    finally:
        staged_path.unlink(missing_ok=True)


def load_credentials():
    from google.oauth2.credentials import Credentials
    import win32crypt

    path = local_directory() / "google-calendar.dpapi"
    if not path.is_file():
        raise ValueError("O Google Agenda ainda precisa ser autorizado neste usuário do Windows.")
    _, content = win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)
    return Credentials.from_authorized_user_info(json.loads(content), SCOPES)


def calendar_service(credentials):
    from googleapiclient.discovery import build

    return build("calendar", "v3", credentials=credentials, cache_discovery=False)


# Janelas segunda–domingo e conversão de eventos adaptadas do ACAL
# legado (impactro/CAgents, 16343a4, tools/ACAL.py).
def day_window(day):
    start = datetime.combine(day, time.min, tzinfo=ZoneInfo(TIMEZONE))
    return start, start + timedelta(days=1)


def week_window(day):
    start, _ = day_window(day - timedelta(days=day.weekday()))
    return start, start + timedelta(days=7)


def event_summary(event):
    conference = event.get("conferenceData", {})
    meet_url = event.get("hangoutLink") or next((
        point.get("uri") for point in conference.get("entryPoints", [])
        if point.get("entryPointType") == "video"
    ), None)
    return {
        "id": event["id"],
        "title": event.get("summary"),
        "start": event.get("start"),
        "end": event.get("end"),
        "status": event.get("status"),
        "free": event.get("transparency") == "transparent",
        "recurrence": event.get("recurrence"),
        "series_id": event.get("recurringEventId"),
        "location": event.get("location"),
        "url": event.get("htmlLink"),
        "meet_url": meet_url,
        "conference_status": conference.get("createRequest", {}).get("status", {}).get("statusCode")
        or ("success" if meet_url else None),
    }


def list_events(service, start, end, *, pending_only=False):
    events = service.events()
    request = events.list(
        calendarId=PRIMARY, timeMin=start.isoformat(), timeMax=end.isoformat(),
        singleEvents=True, orderBy="startTime", showDeleted=False, timeZone=TIMEZONE,
        showHiddenInvitations=pending_only,
    )
    results = []
    while request is not None:
        page = request.execute()
        for item in page.get("items", []):
            if not pending_only or is_pending_invitation(item):
                results.append(event_summary(item))
        request = events.list_next(request, page)
    return results


def is_pending_invitation(event):
    return (
        event.get("status") != "cancelled"
        and not event.get("organizer", {}).get("self")
        and any(
            guest.get("self") and guest.get("responseStatus") == "needsAction"
            for guest in event.get("attendees", [])
        )
    )


def freebusy(service, start, end):
    payload = service.freebusy().query(body={
        "timeMin": start.isoformat(), "timeMax": end.isoformat(),
        "timeZone": TIMEZONE, "items": [{"id": PRIMARY}],
    }).execute()
    calendars = payload.get("calendars", {})
    primary = calendars.get(PRIMARY)
    if primary is None and len(calendars) == 1:
        primary = next(iter(calendars.values()))
    if not primary or primary.get("errors") or "busy" not in primary:
        raise ValueError("O Google não confirmou a disponibilidade no calendário principal.")
    return primary["busy"]


def check_access(service):
    service.events().list(calendarId=PRIMARY, maxResults=1, fields="kind").execute()
    freebusy(service, *day_window(datetime.now(ZoneInfo(TIMEZONE)).date()))


def boundary(value):
    if len(value) == 10:
        return {"date": date.fromisoformat(value).isoformat()}
    if "T" not in value and " " not in value:
        raise ValueError("Use data ou data e hora em formato ISO.")
    parsed = datetime.fromisoformat(value)
    parsed = parsed.replace(tzinfo=ZoneInfo(TIMEZONE)) if parsed.tzinfo is None else parsed
    return {"dateTime": parsed.isoformat(), "timeZone": TIMEZONE}


def event_range(start, end):
    if ("date" in start) != ("date" in end):
        raise ValueError("Use duas datas ou dois horários.")
    if "date" in start:
        valid = date.fromisoformat(end["date"]) > date.fromisoformat(start["date"])
    else:
        valid = datetime.fromisoformat(end["dateTime"]) > datetime.fromisoformat(start["dateTime"])
    if not valid:
        raise ValueError("O fim precisa ser posterior ao início.")
    return {"start": start, "end": end}


def changes(args):
    result = {}
    if args.title is not None:
        if not args.title.strip():
            raise ValueError("Informe um título.")
        result["summary"] = args.title.strip()
    if args.location is not None:
        result["location"] = args.location
    if args.show_as is not None:
        result["transparency"] = {"free": "transparent", "busy": "opaque"}[args.show_as]
    if args.start or args.end:
        if not (args.start and args.end):
            raise ValueError("Informe início e fim juntos.")
        result.update(event_range(boundary(args.start), boundary(args.end)))
    return result


def recurrence(args, start):
    frequency = "weekly" if args.weekly else args.repeat
    if not frequency:
        if args.every is not None or args.on or args.month_day is not None or args.count or args.until:
            raise ValueError("Informe a frequência da recorrência com --repeat.")
        return None

    timed = "dateTime" in start
    if timed:
        first = datetime.fromisoformat(start["dateTime"])
        first_day = first.astimezone(ZoneInfo(start.get("timeZone") or TIMEZONE)).date()
    else:
        first_day = date.fromisoformat(start["date"])
    weekday = WEEKDAYS[first_day.weekday()]
    parts = [f"FREQ={frequency.upper()}"]
    if args.every is not None:
        parts.append(f"INTERVAL={args.every}")
    if args.on:
        days = list(dict.fromkeys(day.upper() for day in args.on))
        if frequency == "weekly":
            if not all(day in WEEKDAYS for day in days) or weekday not in days:
                raise ValueError("Os dias semanais precisam incluir o dia da primeira ocorrência.")
        elif frequency == "monthly":
            match = re.fullmatch(r"(-?[1-5])(" + "|".join(WEEKDAYS) + r")", days[0])
            if len(days) != 1 or match is None or args.month_day is not None:
                raise ValueError("Informe um dia ordinal mensal, como 1MO ou -1FR.")
            ordinal, expected_day = int(match[1]), match[2]
            last_day = monthrange(first_day.year, first_day.month)[1]
            position = (first_day.day - 1) // 7 + 1 if ordinal > 0 else -((last_day - first_day.day) // 7 + 1)
            if expected_day != weekday or position != ordinal:
                raise ValueError("A primeira ocorrência precisa coincidir com o dia ordinal informado.")
        else:
            raise ValueError("--on só é aceito em recorrências semanais e mensais.")
        parts.append("BYDAY=" + ",".join(days))
    if args.month_day is not None:
        last_day = monthrange(first_day.year, first_day.month)[1]
        expected = args.month_day if args.month_day > 0 else last_day + 1 + args.month_day
        if frequency != "monthly" or expected != first_day.day:
            raise ValueError("O dia do mês precisa coincidir com a primeira ocorrência mensal.")
        parts.append(f"BYMONTHDAY={args.month_day}")
    if args.count is not None:
        parts.append(f"COUNT={args.count}")
    if args.until is not None:
        if args.until < first_day:
            raise ValueError("O último dia da recorrência é anterior à primeira ocorrência.")
        if timed:
            zone = ZoneInfo(start.get("timeZone") or TIMEZONE)
            until = datetime.combine(args.until, time(23, 59, 59), tzinfo=zone)
            parts.append(until.astimezone(UTC).strftime("UNTIL=%Y%m%dT%H%M%SZ"))
        else:
            parts.append(args.until.strftime("UNTIL=%Y%m%d"))
    return "RRULE:" + ";".join(parts)


def guest_addresses(addresses):
    guests = {}
    for address in addresses:
        address = address.strip()
        if not re.fullmatch(r"[^@\s,<>]+@[^@\s,<>]+\.[^@\s,<>]+", address):
            raise ValueError("Use um endereço de e-mail por convidado.")
        guests.setdefault(address.casefold(), {"email": address})
    return [guests[key] for key in sorted(guests)]


def meet_request(event_id):
    """Uma solicitação estável por calendário/evento; nunca reutilizar outra sala."""
    request_id = hashlib.sha256(f"cmail-meet:{PRIMARY}:{event_id}".encode("utf-8")).hexdigest()
    return {"createRequest": {
        "requestId": request_id,
        "conferenceSolutionKey": {"type": "hangoutsMeet"},
    }}


def create_event(service, args):
    from googleapiclient.errors import HttpError

    payload = changes(args)
    rule = recurrence(args, payload["start"])
    if rule:
        payload["recurrence"] = [rule]
    guests = guest_addresses(args.invite)
    if guests:
        payload["attendees"] = guests
    event_id = hashlib.sha256(args.request_id.encode("utf-8")).hexdigest()
    if args.meet:
        payload["conferenceData"] = meet_request(event_id)
    fingerprint = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    payload["id"] = event_id
    payload["extendedProperties"] = {"private": {"fsndRequestHash": fingerprint}}
    events = service.events()
    try:
        return events.insert(
            calendarId=PRIMARY, body=payload, sendUpdates="all" if guests else "none",
            **({"conferenceDataVersion": 1} if args.meet else {}),
        ).execute()
    except HttpError as error:
        if error.resp.status != 409:
            raise
        existing = events.get(calendarId=PRIMARY, eventId=payload["id"]).execute()
        previous = existing.get("extendedProperties", {}).get("private", {}).get("fsndRequestHash")
        if previous != fingerprint or existing.get("status") == "cancelled":
            raise ValueError("O identificador de solicitação já pertence a outro evento ou foi cancelado.") from None
        return existing


def edit_event(service, args):
    payload = changes(args)
    events = service.events()
    existing = events.get(calendarId=PRIMARY, eventId=args.id).execute()
    meet_only = args.meet and not payload and not any((
        args.weekly, args.repeat, args.every, args.on, args.month_day, args.count, args.until,
    ))
    if existing.get("attendees") and not meet_only:
        raise ValueError("Edite eventos com convidados pelo Google Agenda.")
    if existing.get("status") == "cancelled" or not existing.get("etag"):
        raise ValueError("O evento não está disponível para edição.")
    rule = recurrence(args, payload.get("start") or existing.get("start", {}))
    if rule:
        if existing.get("recurringEventId"):
            raise ValueError("Use o ID da série para mudar a recorrência.")
        existing_rules = existing.get("recurrence", [])
        if sum(item.startswith("RRULE:") for item in existing_rules) > 1:
            raise ValueError("Edite esta série com várias regras pelo Google Agenda.")
        payload["recurrence"] = [rule, *(item for item in existing_rules if not item.startswith("RRULE:"))]
    if args.meet:
        conference = existing.get("conferenceData", {})
        status = conference.get("createRequest", {}).get("status", {}).get("statusCode")
        if status == "failure":
            raise ValueError("O Google informou falha na geração do Meet; não repetir automaticamente.")
        if not existing.get("hangoutLink") and not conference:
            payload["conferenceData"] = meet_request(args.id)
        elif conference.get("conferenceSolution", {}).get("key", {}).get("type") not in (None, "hangoutsMeet"):
            raise ValueError("O evento já possui outra solução de videoconferência.")
        elif not payload:
            # Reconsultar pending ou reutilizar a sala existente não cria outra solicitação.
            return existing
    if not payload:
        raise ValueError("Informe ao menos um campo para alterar.")
    return patch_event(events, args.id, existing["etag"], payload, "none")


def invite_guests(service, event_id, addresses):
    new_guests = guest_addresses(addresses)
    events = service.events()
    event = events.get(calendarId=PRIMARY, eventId=event_id).execute()
    if not event.get("organizer", {}).get("self") or event.get("status") == "cancelled" or not event.get("etag"):
        raise ValueError("Só é possível convidar pessoas para um evento que você organiza e está ativo.")
    previous = event.get("attendees", [])
    if event.get("attendeesOmitted") or any(not guest.get("email") for guest in previous):
        raise ValueError("O Google não retornou a lista completa de convidados.")
    known = {guest["email"].casefold() for guest in previous}
    additions = [guest for guest in new_guests if guest["email"].casefold() not in known]
    if not additions:
        return {"event": event_summary(event), "added": 0}
    writable = {"email", "displayName", "optional", "resource", "responseStatus", "comment", "additionalGuests"}
    attendees = [{key: value for key, value in guest.items() if key in writable} for guest in previous]
    updated = patch_event(events, event_id, event["etag"], {"attendees": attendees + additions}, "all")
    return {"event": event_summary(updated), "added": len(additions)}


def patch_event(events, event_id, etag, payload, send_updates):
    request = events.patch(
        calendarId=PRIMARY, eventId=event_id, body=payload, sendUpdates=send_updates,
        **({"conferenceDataVersion": 1} if "conferenceData" in payload else {}),
    )
    request.headers["If-Match"] = etag
    return request.execute()


def positive_integer(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Use um número maior que zero.")
    return number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Google Agenda do CMAIL")
    parser.add_argument("--config", type=Path, default=Path("config/cmail.calendar.local.json"), help="Referência privada de estado; não contém token")
    parser.add_argument("--state-dir", default=STATE_DIRECTORY, help="Diretório privado desta autorização Calendar")
    commands = parser.add_subparsers(dest="command", required=True)
    auth = commands.add_parser("auth")
    auth.add_argument("--client-file", required=True, type=Path)
    auth.add_argument("--expected-email", required=True)
    commands.add_parser("status")
    for command in ("list", "freebusy", "pending-invites"):
        sub = commands.add_parser(command)
        sub.add_argument("--date", type=date.fromisoformat)
        sub.add_argument("--week", action="store_true")
    commands.add_parser("get").add_argument("id")
    invite = commands.add_parser("invite")
    invite.add_argument("id")
    invite.add_argument("--email", action="append", required=True)
    for command in ("create", "edit"):
        sub = commands.add_parser(command)
        required = command == "create"
        for field in ("title", "start", "end"):
            sub.add_argument("--" + field, required=required)
        sub.add_argument("--location")
        sub.add_argument("--show-as", choices=("free", "busy"))
        sub.add_argument("--meet", action="store_true", help="Gerar Google Meet ou reutilizar a sala existente, sem convidar pessoas")
        pattern = sub.add_mutually_exclusive_group()
        pattern.add_argument("--weekly", action="store_true")
        pattern.add_argument("--repeat", choices=("daily", "weekly", "monthly", "yearly"))
        sub.add_argument("--every", type=positive_integer)
        sub.add_argument("--on", nargs="+")
        sub.add_argument("--month-day", type=int, choices=[*range(-31, 0), *range(1, 32)])
        end = sub.add_mutually_exclusive_group()
        end.add_argument("--count", type=positive_integer)
        end.add_argument("--until", type=date.fromisoformat)
        if required:
            sub.add_argument("--request-id", required=True)
            sub.add_argument("--invite", action="append", default=[])
        else:
            sub.add_argument("id")
    return parser.parse_args(argv)


def run(args):
    global STATE_DIRECTORY, TIMEZONE, PRIMARY
    STATE_DIRECTORY = args.state_dir
    if not STATE_DIRECTORY and args.config.is_file():
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        STATE_DIRECTORY = config["stateDirectory"]
        TIMEZONE = config.get("timeZone", TIMEZONE)
        PRIMARY = config.get("calendarId", "primary")
    if args.command == "auth":
        authorize(args.client_file, args.expected_email)
        return {"authorized": True}
    service = calendar_service(load_credentials())
    if args.command == "status":
        check_access(service)
        return {"authorized": True, "calendar": PRIMARY}
    if args.command in ("list", "freebusy", "pending-invites"):
        day = args.date or datetime.now(ZoneInfo(TIMEZONE)).date()
        start, end = (week_window if args.week else day_window)(day)
        if args.command == "freebusy":
            result = freebusy(service, start, end)
        else:
            result = list_events(service, start, end, pending_only=args.command == "pending-invites")
        return {"from": start.isoformat(), "until": end.isoformat(), args.command: result}
    if args.command == "get":
        return event_summary(service.events().get(calendarId=PRIMARY, eventId=args.id).execute())
    if args.command == "invite":
        return invite_guests(service, args.id, args.email)
    return event_summary(create_event(service, args) if args.command == "create" else edit_event(service, args))


def main(argv=None):
    try:
        result = run(parse_args(argv))
    except ValueError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
        return 1
    except ModuleNotFoundError:
        print(json.dumps({"error": "Instale crania-cmail[calendar]."}), file=sys.stderr)
        return 1
    except Exception as error:
        status = getattr(getattr(error, "resp", None), "status", None)
        print(json.dumps({"error": type(error).__name__, "google_status": status}), file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
