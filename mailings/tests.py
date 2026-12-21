from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import Group
from users.models import User
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from .models import Attempt, Mailing, Message, Recipient


class MailingTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("owner", "owner@example.org")
        self.other = User.objects.create_user("other", "other@example.org")
        self.client.force_login(self.owner)
        now = timezone.now()
        self.recipient = Recipient.objects.create(owner=self.owner, email="a@example.org", full_name="Анна")
        self.message = Message.objects.create(owner=self.owner, subject="Тема", body="Текст")
        self.item = Mailing.objects.create(
            owner=self.owner, message=self.message, start_time=now - timedelta(hours=1),
            end_time=now + timedelta(hours=1),
        )
        self.item.recipients.add(self.recipient)
        self.url = f"/mailings/{self.item.pk}/"

    def test_window(self):
        for moment, status in (
            (self.item.start_time - timedelta(seconds=1), "Создана"),
            (self.item.start_time, "Запущена"),
            (self.item.end_time, "Запущена"),
            (self.item.end_time + timedelta(seconds=1), "Завершена"),
        ):
            with patch("django.utils.timezone.now", return_value=moment):
                self.client.get(self.url)
                self.item.refresh_from_db()
                self.assertEqual(self.item.status, status)
                self.client.post(self.url + "send/")
                self.assertEqual(self.client.get("/").context["active"], int(status == "Запущена"))
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(mail.outbox[0].to, [self.recipient.email])

    def test_failure_does_not_stop_delivery(self):
        self.item.recipients.add(Recipient.objects.create(owner=self.owner, email="b@example.org", full_name="Борис"))
        with patch("mailings.services.send_mail", side_effect=[OSError("SMTP"), 1]):
            self.client.post(self.url + "send/")
        self.assertTrue(Attempt.objects.filter(status="Не успешно", server_response="SMTP").exists())
        report = self.client.get("/report/").context
        self.assertEqual((report["success"], report["failed"], report["sent"]), (1, 1, 1))

    def test_permissions(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(self.url + "send/").status_code, 404)
        self.assertEqual(self.client.post(self.url + "disable/").status_code, 403)
        self.other.groups.add(Group.objects.get(name="Менеджер"))
        self.assertEqual(self.client.get(self.url).status_code, 200)
        for action in ("edit/", "delete/", "send/"):
            self.assertEqual(self.client.post(self.url + action).status_code, 404)
        self.client.post(self.url + "disable/")
        self.client.force_login(self.owner)
        self.client.post(self.url + "send/")
        self.assertFalse(Attempt.objects.exists())
        self.assertEqual(self.client.get("/").context["active"], 0)
