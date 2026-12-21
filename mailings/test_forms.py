from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from users.models import User
from .models import Mailing, Message, Recipient


class FormTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("anna", "anna@example.org")
        self.client.force_login(self.user)
        self.now = timezone.localtime()

    def date(self, hours: int) -> str:
        return (self.now + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")

    def test_crud(self):
        self.assertEqual(self.client.get("/").context["clients"], 0)
        records = [
            ("recipients", Recipient, {"full_name": "Анна", "email": "test@example.org"}),
            ("messages", Message, {"subject": "Событие", "body": "Приглашение"}),
            ("mailings", Mailing, {"start_time": self.date(1), "end_time": self.date(2)}),
        ]
        for section, model, data in records:
            if model == Mailing:
                data.update(message=Message.objects.get().pk, recipients=[Recipient.objects.get().pk])
            url = f"/{section}/"
            self.assertContains(self.client.get(url + "new/"), "Сохранить")
            self.client.post(url + "new/", data)
            item = model.objects.get(owner=self.user)
            self.assertContains(self.client.get(url), str(item))
            detail = f"{url}{item.pk}/"
            self.assertContains(self.client.get(detail), "Изменить")
            field = next(iter(data))
            if model == Mailing:
                data.update(start_time=self.date(3), end_time=self.date(4))
            else:
                data[field] = "Изменено"
            self.assertRedirects(self.client.post(detail + "edit/", data), detail)
            item.refresh_from_db()
            self.assertEqual(getattr(item, field) if model != Mailing else timezone.localtime(
                item.start_time
            ).strftime("%Y-%m-%dT%H:%M"), data[field])
        self.assertEqual(self.client.get("/").context["clients"], 1)
        for section, model, _ in reversed(records):
            url = f"/{section}/{model.objects.get().pk}/delete/"
            self.assertContains(self.client.get(url), "Удалить")
            self.client.post(url)
            self.assertFalse(model.objects.exists())
        self.assertEqual(self.client.get("/").context["clients"], 0)

    def test_validation_and_foreign_keys(self):
        recipient = Recipient.objects.create(owner=self.user, full_name="Анна", email="test@example.org")
        message = Message.objects.create(owner=self.user, subject="Тема", body="Текст")
        data = {"message": message.pk, "recipients": [recipient.pk]}
        for start, end in [(-1, 2), (1, 1), (2, 1)]:
            data.update(start_time=self.date(start), end_time=self.date(end))
            self.assertTrue(self.client.post("/mailings/new/", data).context["form"].errors)
        other = User.objects.create_user("other", "other@example.org")
        self.client.force_login(other)
        data.update(start_time=self.date(1), end_time=self.date(2))
        errors = self.client.post("/mailings/new/", data).context["form"].errors
        self.assertEqual(set(errors), {"recipients", "message"})
        self.assertFalse(Mailing.objects.exists())

    def test_cache(self):
        cache.clear()
        response = self.client.get("/style.css")
        self.assertIn("max-age=3600", response["Cache-Control"])
        with self.assertTemplateNotUsed("style.css"):
            self.client.get("/style.css")
        self.assertNotIn("max-age=3600", self.client.get("/report/").get("Cache-Control", ""))
