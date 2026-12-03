from datetime import date
from unittest import TestCase
from unittest.mock import Mock

from googleapiclient.errors import HttpError

from cmail.calendar import google as agenda


class GoogleAgendaTest(TestCase):
    def test_week_goes_from_monday_until_following_monday(self):
        start, end = agenda.week_window(date(2026, 12, 6))
        self.assertEqual(start.isoformat(), "2026-11-30T00:00:00-03:00")
        self.assertEqual(end.isoformat(), "2026-12-07T00:00:00-03:00")

    def test_weekly_all_day_creation_reuses_id_and_detects_conflict(self):
        service = Mock()
        events = service.events.return_value
        args = agenda.parse_args([
            "create", "--title", "Visitar clientes", "--request-id", "pedido-1",
            "--start", "2026-12-09", "--end", "2026-12-10", "--weekly", "--show-as", "free",
        ])
        insert = events.insert.return_value.execute
        insert.return_value = {"id": "inserted"}
        agenda.create_event(service, args)
        payload = events.insert.call_args.kwargs["body"]
        self.assertEqual(payload["recurrence"], ["RRULE:FREQ=WEEKLY"])
        self.assertEqual(payload["end"], {"date": "2026-12-10"})
        self.assertEqual(payload["transparency"], "transparent")
        self.assertEqual(events.insert.call_args.kwargs["sendUpdates"], "none")

        insert.side_effect = HttpError(Mock(status=409, reason="Conflict"), b"{}")
        events.get.return_value.execute.return_value = payload
        self.assertEqual(agenda.create_event(service, args), payload)
        events.get.assert_called_with(calendarId="primary", eventId=payload["id"])
        args.title = "Outro compromisso"
        with self.assertRaises(ValueError):
            agenda.create_event(service, args)

    def test_edit_preserves_unmentioned_fields_and_requires_current_etag(self):
        service = Mock()
        events = service.events.return_value
        events.get.return_value.execute.return_value = {"id": "event", "etag": '"abc"'}
        request = events.patch.return_value
        request.headers = {}
        agenda.edit_event(service, agenda.parse_args(["edit", "event", "--title", "Revisado"]))
        events.patch.assert_called_once_with(
            calendarId="primary", eventId="event", body={"summary": "Revisado"}, sendUpdates="none"
        )
        self.assertEqual(request.headers["If-Match"], '"abc"')

    def test_freebusy_does_not_report_availability_when_the_api_denies_access(self):
        service = Mock()
        service.freebusy.return_value.query.return_value.execute.return_value = {
            "calendars": {"primary": {"errors": [{"reason": "notFound"}]}}
        }
        with self.assertRaises(ValueError):
            agenda.freebusy(service, *agenda.day_window(date(2026, 12, 4)))

    def test_recurrence_custom_intervals_and_end_dates(self):
        cases = [
            ("2026-12-07T09:00", ["--repeat", "monthly", "--on", "1MO", "--count", "3"],
             "RRULE:FREQ=MONTHLY;BYDAY=1MO;COUNT=3"),
            ("2026-12-15", ["--repeat", "monthly", "--month-day", "15", "--until", "2027-03-31"],
             "RRULE:FREQ=MONTHLY;BYMONTHDAY=15;UNTIL=20270331"),
            ("2026-12-09T09:00", ["--repeat", "weekly", "--every", "2", "--on", "WE", "FR",
                                  "--until", "2026-12-30"],
             "RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=WE,FR;UNTIL=20261231T025959Z"),
        ]
        for start, options, expected in cases:
            with self.subTest(start=start, options=options):
                args = agenda.parse_args(["edit", "series", *options])
                self.assertEqual(agenda.recurrence(args, agenda.boundary(start)), expected)
        args = agenda.parse_args(["edit", "series", "--repeat", "monthly", "--on", "1MO"])
        with self.assertRaises(ValueError):
            agenda.recurrence(args, agenda.boundary("2026-12-14"))

    def test_create_with_guests_requests_google_notifications(self):
        service = Mock()
        events = service.events.return_value
        args = agenda.parse_args([
            "create", "--title", "Reunião", "--request-id", "convite-1",
            "--start", "2026-12-09T09:00", "--end", "2026-12-09T09:30",
            "--invite", "guest@example.com", "--invite", "GUEST@example.com",
        ])
        agenda.create_event(service, args)
        request = events.insert.call_args.kwargs
        self.assertEqual(request["body"]["attendees"], [{"email": "guest@example.com"}])
        self.assertEqual(request["sendUpdates"], "all")

    def test_invite_preserves_existing_rsvp_and_skips_existing_guest_on_retry(self):
        service = Mock()
        events = service.events.return_value
        read = events.get.return_value.execute
        request = events.patch.return_value
        request.headers = {}
        request.execute.return_value = {"id": "meeting"}
        event = {"id": "meeting", "etag": '"abc"', "organizer": {"self": True},
                 "attendees": [{"email": "old@example.com", "responseStatus": "accepted", "self": False}]}
        read.return_value = event
        self.assertEqual(agenda.invite_guests(service, "meeting", ["new@example.com"])["added"], 1)
        events.patch.assert_called_once_with(
            calendarId="primary", eventId="meeting", sendUpdates="all",
            body={"attendees": [{"email": "old@example.com", "responseStatus": "accepted"},
                                {"email": "new@example.com"}]},
        )
        read.return_value = dict(event, attendees=[*event["attendees"], {"email": "new@example.com"}])
        self.assertEqual(agenda.invite_guests(service, "meeting", ["NEW@example.com"])["added"], 0)
        read.return_value = dict(event, organizer={"self": False})
        with self.assertRaises(ValueError):
            agenda.invite_guests(service, "meeting", ["another@example.com"])
        self.assertEqual(events.patch.call_count, 1)

    def test_pending_invites_include_hidden_events_and_only_return_pending_self(self):
        service = Mock()
        events = service.events.return_value
        pending = {"id": "pending", "attendees": [{"self": True, "responseStatus": "needsAction"}]}
        events.list.return_value.execute.return_value = {"items": [
            pending,
            dict(pending, id="organized", organizer={"self": True}),
            {"id": "accepted", "attendees": [{"self": True, "responseStatus": "accepted"}]},
        ]}
        events.list_next.return_value = None
        result = agenda.list_events(service, *agenda.day_window(date(2026, 12, 7)), pending_only=True)
        self.assertEqual([event["id"] for event in result], ["pending"])
        self.assertTrue(events.list.call_args.kwargs["showHiddenInvitations"])
        events.patch.assert_not_called()
