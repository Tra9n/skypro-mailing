from urllib.parse import urlsplit

from django.contrib.auth.models import Group
from django.core import mail
from django.utils.crypto import get_random_string
from django.test import Client, TestCase

from .models import User


class AccountTests(TestCase):
    def test_registration_login_reset_and_block(self):
        password = get_random_string(20)
        response = self.client.post("/register/", {
            "username": "student", "email": "student@example.org",
            "password1": password, "password2": password,
        }, follow=True)
        self.assertContains(response, "Подтвердите регистрацию")
        user = User.objects.get(username="student")
        self.assertFalse(self.client.login(username=user.username, password=password))
        activation = urlsplit(mail.outbox[0].body.strip()).path
        self.client.get(activation)
        self.assertRedirects(self.client.post("/accounts/login/", {
            "username": user.username, "password": password,
        }), "/")
        self.assertRedirects(self.client.post("/accounts/logout/"), "/")
        self.client.post("/accounts/password_reset/", {"email": user.email}, follow=True)
        reset = urlsplit(mail.outbox[-1].body.strip().splitlines()[-1]).path
        form = self.client.get(reset, follow=True)
        self.assertContains(form, "Новый пароль")
        new = password + "new"
        result = self.client.post(form.request["PATH_INFO"], {
            "new_password1": new, "new_password2": new,
        }, follow=True)
        self.assertContains(result, "Пароль сохранён")
        self.assertTrue(self.client.login(username=user.username, password=new))
        self.assertEqual(self.client.get("/users/").status_code, 403)
        manager = User.objects.create_user("manager", "manager@example.org")
        manager.groups.add(Group.objects.get(name="Менеджер"))
        second = Client()
        second.force_login(manager)
        self.assertContains(second.get("/users/"), user.email)
        second.post(f"/users/{user.pk}/block/")
        self.client.get(activation)
        self.assertEqual(self.client.get("/report/").status_code, 302)
        self.assertFalse(self.client.login(username=user.username, password=new))
